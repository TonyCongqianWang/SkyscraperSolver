/* GNU/ELF link-time interposition, scoped to references from the solver. */
#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <time.h>
#include "work_instrumentation.h"
#include "lookahead_dive_internal.h"
#include "../solver_api.h"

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

static int mode;
static unsigned long long at_stop;

SKY_API void guard_mode(int value)
{
    mode = value;
    at_stop = 0;
}

SKY_API unsigned long long guard_at_stop(void) { return at_stop; }

int __real_clock_gettime(clockid_t clock, struct timespec *value);
int __wrap_clock_gettime(clockid_t clock, struct timespec *value)
{
    if (mode > 0 && clock == CLOCK_MONOTONIC && --mode == 0)
        sky_request_stop();
    if ((mode == -2 && clock == CLOCK_PROCESS_CPUTIME_ID)
        || (mode == -3 && clock == CLOCK_MONOTONIC))
        return -1;
    return __real_clock_gettime(clock, value);
}

__attribute__((no_instrument_function))
void __cyg_profile_func_enter(void *function, void *caller)
{
    (void)caller;
    if (mode == -1 && function == (void *)search_probe)
    {
        mode = 0;
        at_stop = work_get(WORK_ASSIGNMENT);
        sky_request_stop();
    }
}

__attribute__((no_instrument_function))
void __cyg_profile_func_exit(void *function, void *caller)
{
    (void)function; (void)caller;
}
