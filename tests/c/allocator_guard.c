/* GNU/ELF link-time interposition, scoped to references from the solver.
 * The clock_gettime wrap drives the runtime fault injection below. The
 * allocator wraps do not reach runtime: the solver references no allocator,
 * so -flto discards them, and a new reference fails at link time instead.
 * test_libraries_import_no_allocator_or_exit checks the real libraries. */
#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <time.h>
#include "work_instrumentation.h"
#include "lookahead_dive_internal.h"
#include "lookahead_line_probe.h"
#include "skyscraper/solver_api.h"

void *__wrap_malloc(size_t size) { (void)size; abort(); }
void *__wrap_calloc(size_t count, size_t size) { (void)count; (void)size; abort(); }
void *__wrap_realloc(void *ptr, size_t size) { (void)ptr; (void)size; abort(); }
void __wrap_free(void *ptr) { (void)ptr; abort(); }
void *__wrap_aligned_alloc(size_t alignment, size_t size)
{
    (void)alignment; (void)size; abort();
}
int __wrap_posix_memalign(void **ptr, size_t alignment, size_t size)
{
    (void)ptr; (void)alignment; (void)size; abort();
}
char *__wrap_strdup(const char *text) { (void)text; abort(); }

static struct {
    int mode;
    void *workspace;
    unsigned long long at_stop;
} guard;

SKY_API void guard_mode(int value, void *workspace)
{
    guard.mode = value;
    guard.workspace = workspace;
    guard.at_stop = 0;
}

SKY_API unsigned long long guard_at_stop(void) { return guard.at_stop; }

int __real_clock_gettime(clockid_t clock, struct timespec *value);
/* Mode -4 fails the thread CPU clock used by CPU budgets. Mode -5 requests
 * a stop during the second thread CPU read (the first budget check) and
 * reports a time far past any deadline, so the stop races a budget trip. */
int __wrap_clock_gettime(clockid_t clock, struct timespec *value)
{
    if (guard.mode == -4 && clock == CLOCK_THREAD_CPUTIME_ID)
        return -1;
    if (guard.mode == -5 && clock == CLOCK_THREAD_CPUTIME_ID && ++guard.at_stop == 2)
    {
        sky_request_stop(guard.workspace);
        value->tv_sec = 1 << 30;
        value->tv_nsec = 0;
        return 0;
    }
    if (guard.mode > 0 && clock == CLOCK_MONOTONIC && --guard.mode == 0)
        sky_request_stop(guard.workspace);
    if ((guard.mode == -2 && clock == CLOCK_PROCESS_CPUTIME_ID)
        || (guard.mode == -3 && clock == CLOCK_MONOTONIC))
        return -1;
    return __real_clock_gettime(clock, value);
}

__attribute__((no_instrument_function))
void __cyg_profile_func_enter(void *function, void *caller)
{
    (void)caller;
    t_work_state *work;

    if (guard.mode == -1 && (function == (void *)search_probe
        || function == (void *)line_probe_applies))
    {
        guard.mode = 0;
        work = &((t_solver_state *)guard.workspace)->work;
        /* A probe node assigns; a line probe's predicate checks candidates. */
        guard.at_stop = work_get(work, WORK_ASSIGNMENT)
            + work_get(work, WORK_DP_CANDIDATE_CHECK);
        sky_request_stop(guard.workspace);
    }
}

__attribute__((no_instrument_function))
void __cyg_profile_func_exit(void *function, void *caller)
{
    (void)function; (void)caller;
}
