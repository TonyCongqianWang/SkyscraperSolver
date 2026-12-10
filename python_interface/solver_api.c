#define _POSIX_C_SOURCE 200809L
#include "solver_api.h"
#include "puzzle_init.h"
#include "puzzle_solver.h"
#include "solution_storage.h"
#include "rule_checking.h"
#include "fixed_cells.h"
#include "search_timeout.h"
#include "work_instrumentation.h"
#include <string.h>
#include <time.h>
#ifdef _WIN32
# include <windows.h>
#endif

/* reset_instance_state clears every byte before stop; nothing may follow it
 * except tail padding. Mirrored at runtime in robustness_harness.c. */
_Static_assert(sizeof(t_solver_state) - offsetof(t_solver_state, stop)
    - sizeof(t_search_stop) < _Alignof(t_solver_state),
    "t_search_stop stop must be the last member of t_solver_state");

uint32_t sky_abi_version(void) { return 2; }
uint32_t sky_capabilities(void)
{
    uint32_t flags = 0;
#ifdef PYTHON_TUNABLE
    flags |= SKY_TUNABLE;
#endif
#ifdef WORK_INSTRUMENTED
    flags |= SKY_WORK;
#endif
#ifdef WORK_MICRO_TIMING
    flags |= SKY_MICRO;
#endif
    return flags;
}
uint32_t sky_max_size(void) { return MAX_SIZE; }
size_t sky_workspace_size(void) { return sizeof(t_solver_state); }
size_t sky_workspace_alignment(void) { return _Alignof(t_solver_state); }
size_t sky_scratch_size(uint64_t limit) { return solution_storage_size(limit); }
size_t sky_scratch_alignment(void) { return _Alignof(t_node_state); }
size_t sky_result_size(void) { return sizeof(sky_result); }
size_t sky_batch_size(void) { return sizeof(sky_batch); }
size_t sky_work_count(void)
{
    return sky_capabilities() & SKY_WORK ? WORK_COUNT : 0;
}
uint64_t sky_micro_ticks_per_second(void)
{
    return sky_capabilities() & SKY_MICRO ? UINT64_C(1000000000) : 0;
}
const char *sky_work_name(size_t index)
{
#ifdef WORK_INSTRUMENTED
    if (index < WORK_COUNT)
        return work_counter_name((t_work_counter)index);
#else
    (void)index;
#endif
    return NULL;
}
void sky_request_stop(void *workspace)
{
    t_solver_state *puzzle = workspace;
    search_request_stop(&puzzle->stop);
}

void sky_clear_stop(void *workspace)
{
    t_solver_state *puzzle = workspace;
    search_clear_stop(&puzzle->stop);
}

static uint64_t now_ns(void)
{
#ifdef _WIN32
    LARGE_INTEGER tick, freq;
    if (!QueryPerformanceCounter(&tick) || !QueryPerformanceFrequency(&freq)
        || freq.QuadPart <= 0)
        return UINT64_MAX;
    return (uint64_t)(tick.QuadPart / freq.QuadPart) * UINT64_C(1000000000)
        + (uint64_t)((long double)(tick.QuadPart % freq.QuadPart)
            * 1000000000.0L / freq.QuadPart);
#else
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts))
        return UINT64_MAX;
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
#endif
}

static int product(size_t a, size_t b, size_t *out)
{
    if (b && a > SIZE_MAX / b)
        return 0;
    *out = a * b;
    return 1;
}

static int buffer_ok(sky_buffer b, size_t count, size_t stride,
        size_t alignment, int optional)
{
    size_t required;
    if (!b.data)
        return b.bytes == 0 && (optional || count == 0);
    return product(count, stride, &required) && b.bytes >= required
        && (uintptr_t)b.data % alignment == 0
        && b.bytes <= UINTPTR_MAX - (uintptr_t)b.data;
}

int sky_workspace_init(void *workspace, size_t bytes)
{
    const sky_buffer buffer = {workspace, bytes};
    t_solver_state *puzzle = workspace;

    if (!buffer_ok(buffer, 1, sizeof(*puzzle), _Alignof(t_solver_state), 0))
        return -1;
    search_stop_init(&puzzle->stop);
    return 0;
}

static int disjoint(const sky_buffer *buffers, size_t count)
{
    size_t i, j;
    for (i = 0; i < count; ++i)
        for (j = i + 1; j < count; ++j)
            if (buffers[i].bytes && buffers[j].bytes
                && (uintptr_t)buffers[i].data < (uintptr_t)buffers[j].data + buffers[j].bytes
                && (uintptr_t)buffers[j].data < (uintptr_t)buffers[i].data + buffers[i].bytes)
                return 0;
    return 1;
}

static int valid_batch(const sky_batch *b, size_t *processed, size_t *grid_stride)
{
    size_t cells, slots, scratch;
    sky_buffer descriptor = {(void *)b, sizeof(*b)};
    sky_buffer progress = {processed, sizeof(*processed)};
    if (!buffer_ok(descriptor, 1, sizeof(*b), _Alignof(sky_batch), 0)
        || !buffer_ok(progress, 1, sizeof(*processed), _Alignof(size_t), 0)
        || b->size < 1 || b->size > MAX_SIZE || b->timing > 1)
        return 0;
    cells = b->size * b->size;
    scratch = sky_scratch_size(b->max_solutions);
    if (!scratch)
        return 0;
    slots = scratch / sizeof(t_node_state);
    if (!product(slots, cells, grid_stride))
        return 0;
    const sky_buffer buffers[] = {descriptor, progress, b->workspace, b->scratch,
        b->clues, b->givens, b->results, b->grids, b->work, b->micro};
    return buffer_ok(b->workspace, 1, sizeof(t_solver_state),
                _Alignof(t_solver_state), 0)
        && buffer_ok(b->scratch, 1, scratch, _Alignof(t_node_state), 0)
        && buffer_ok(b->clues, b->count, 4 * b->size, 1, 0)
        && buffer_ok(b->givens, b->count, cells, 1, 1)
        && buffer_ok(b->results, b->count, sizeof(sky_result),
                _Alignof(sky_result), 0)
        && buffer_ok(b->grids, b->count, *grid_stride, 1, 1)
        && (!b->work.data || (sky_capabilities() & SKY_WORK))
        && (!b->micro.data || (sky_capabilities() & SKY_MICRO))
        && buffer_ok(b->work, b->count, WORK_COUNT * sizeof(uint64_t),
                _Alignof(uint64_t), 1)
        && buffer_ok(b->micro, b->count, 4 * WORK_COUNT * sizeof(uint64_t),
                _Alignof(uint64_t), 1)
        && disjoint(buffers, sizeof(buffers) / sizeof(*buffers));
}

static int initialize(t_solver_state *p, const sky_batch *b, size_t row)
{
    uint8_t clues[4 * MAX_SIZE], given_row[MAX_CELL_COUNT];
    const uint8_t *givens = b->givens.data ? given_row : NULL;
    size_t i, n = b->size;
    /* Validate and use only a private copy: ctypes releases the GIL, so
     * another thread may write the caller's buffers while C runs. */
    memcpy(clues, (const uint8_t *)b->clues.data + row * 4 * n, 4 * n);
    if (givens)
        memcpy(given_row, (const uint8_t *)b->givens.data + row * n * n, n * n);
    for (i = 0; i < 4 * n; ++i)
        if (clues[i] > n)
            return 0;
    if (givens)
        for (i = 0; i < n * n; ++i)
            if (givens[i] > n)
                return 0;
    reset_instance_state(p);
    work_reset();
    if (!bind_solution_storage(p, b->max_solutions, b->scratch.data,
            b->scratch.bytes) || !init_puzzle_bound(p, (int)n))
        return 0;
    for (i = 0; i < 4 * n; ++i)
        set_puzzle_clue(p, (int)i, clues[i]);
    if (givens)
        memcpy(p->given_grid, givens, n * n);
    return !check_rule_violations(p);
}

/* Solved cells are singleton domains; read each value from its domain. */
static void copy_grid(uint8_t *out, const t_node_state *node, int cells)
{
    int j;

    for (j = 0; j < cells; ++j)
        out[j] = (uint8_t)get_cell_value(node, j);
}

static void snapshot(const sky_batch *b, size_t row)
{
    size_t i;
    if (b->work.data)
        for (i = 0; i < WORK_COUNT; ++i)
            ((uint64_t *)b->work.data)[row * WORK_COUNT + i] = work_get(i);
#ifdef WORK_MICRO_TIMING
    if (b->micro.data)
        for (i = 0; i < WORK_COUNT; ++i)
        {
            unsigned long long values[4];
            size_t j;
            work_micro_get(i, values);
            for (j = 0; j < 4; ++j)
                ((uint64_t *)b->micro.data)[(row * WORK_COUNT + i) * 4 + j]
                    = values[j];
        }
#endif
}

static void solve_row(const sky_batch *b, size_t row, size_t grid_stride)
{
    t_solver_state *p = b->workspace.data;
    sky_result *r = (sky_result *)b->results.data + row;
    uint64_t start = b->timing ? now_ns() : 0;
    uint64_t setup_end, solve_end;
    size_t i;
    if (!initialize(p, b, row))
    {
        r->status = SKY_INVALID;
        p->solutions = NULL;
        return;
    }
    setup_end = b->timing ? now_ns() : 0;
    solve_puzzle(p, -1);
    solve_end = b->timing ? now_ns() : 0;
    r->status = SKY_COMPLETE;
    if (search_timeout_failed() || p->search_failed)
        r->status = SKY_ERROR;
    else if (search_timeout_stopped())
        r->status = SKY_CANCELLED;
    else if (solution_limit_reached(p))
        r->status = SKY_LIMIT;
    /* A provisional final solution may satisfy a positive limit under
     * existing search semantics. Do not expose it after an interrupted run. */
    if (r->status == SKY_CANCELLED || r->status == SKY_ERROR)
        rollback_provisional_solution(p);
    if (start == UINT64_MAX || setup_end == UINT64_MAX || solve_end == UINT64_MAX
        || start > setup_end || setup_end > solve_end)
        r->status = SKY_ERROR;
    else
    {
        r->setup_ns = setup_end - start;
        r->solve_ns = solve_end - setup_end;
    }
#ifdef WORK_MICRO_TIMING
    if (work_micro_clock_failed())
        r->status = SKY_ERROR;
#endif
    r->solutions_found = p->solutions_found;
    r->nodes = p->nodes_visited;
    r->main_nodes = p->main_nodes_visited;
    r->stored = p->max_solutions == 0 && p->solutions_found > 0
        ? 1 : p->solutions_found;
    if (b->grids.data)
        for (i = 0; i < r->stored; ++i)
            copy_grid((uint8_t *)b->grids.data + row * grid_stride
                + i * p->squared_size, &p->solutions[i], p->squared_size);
    snapshot(b, row);
    p->solutions = NULL;
}

int sky_solve_batch(const sky_batch *b, size_t *processed)
{
    size_t row, grid_stride;
    const t_solver_state *puzzle;

    if (!valid_batch(b, processed, &grid_stride))
        return -1;
    *processed = 0;
    if (!b->count)
        return 0;
    memset(b->results.data, 0, b->count * sizeof(sky_result));
    puzzle = b->workspace.data;
    for (row = 0; row < b->count && !search_stop_requested(&puzzle->stop); ++row)
    {
        solve_row(b, row, grid_stride);
        *processed = row + 1;
    }
    return 0;
}
