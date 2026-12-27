#include "skyscraper/solver_api.h"
#include "puzzle_init.h"
#include "puzzle_solver.h"
#include "solution_growth.h"
#include "solution_storage.h"
#include "rule_checking.h"
#include "search_timeout.h"
#include "params_config.h"
#include "monotonic_clock.h"
#include "work_instrumentation.h"
#include <math.h>
#include <string.h>

#define SKY_ABI_VERSION 9
#define SKY_STRING(x) #x
#define SKY_XSTRING(x) SKY_STRING(x)
#ifndef SKY_VARIANT
# define SKY_VARIANT "unknown"
#endif
#ifndef SKY_GIT_COMMIT
# define SKY_GIT_COMMIT "unknown"
#endif
#if defined(__clang__)
# define SKY_COMPILER "clang " __clang_version__
#elif defined(__GNUC__)
# define SKY_COMPILER "gcc " __VERSION__
#else
# define SKY_COMPILER "unknown"
#endif

uint32_t sky_abi_version(void) { return SKY_ABI_VERSION; }
const char *sky_build_info(void)
{
    return "variant=" SKY_VARIANT ";abi=" SKY_XSTRING(SKY_ABI_VERSION)
        ";commit=" SKY_GIT_COMMIT ";compiler=" SKY_COMPILER;
}
uint32_t sky_capabilities(void)
{
    uint32_t flags = 0;
#ifdef SKY_MUTABLE_PARAMETERS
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
size_t sky_scratch_alignment(void) { return _Alignof(t_solution); }
size_t sky_result_size(void) { return sizeof(sky_result); }
size_t sky_batch_size(void) { return sizeof(sky_batch); }
size_t sky_budget_size(void) { return sizeof(sky_budget); }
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
static int nonnegative(double value)
{
    return isfinite(value) && value >= 0;
}

int sky_set_work_model(void *workspace, const double *coefficients, size_t count,
    double intercept)
{
    t_solver_state *puzzle = workspace;
    size_t i;
    if (!(sky_capabilities() & SKY_WORK) || !puzzle || !coefficients
        || count != WORK_COUNT || !nonnegative(intercept))
        return -1;
    for (i = 0; i < count; ++i)
        if (!nonnegative(coefficients[i]))
            return -1;
    memcpy(puzzle->work_model.coefficients, coefficients,
        sizeof(puzzle->work_model.coefficients));
    puzzle->work_model.intercept = intercept;
    puzzle->work_model.set = 1;
    return 0;
}

int sky_clear_work_model(void *workspace)
{
    t_solver_state *puzzle = workspace;
    if (!(sky_capabilities() & SKY_WORK) || !puzzle)
        return -1;
    puzzle->work_model.set = 0;
    return 0;
}

static int budget_ok(const t_solver_state *puzzle, sky_budget budget)
{
    return nonnegative(budget.work_seconds)
        && (budget.work_seconds == 0 || puzzle->work_model.set);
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
    unsigned long long ns;
    return monotonic_nanoseconds(&ns) ? ns : UINT64_MAX;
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
    /* The buffer may hold anything: start from the compiled defaults and
     * no work model. */
    puzzle->config.ready = 0;
    solver_config_ensure(&puzzle->config);
    memset(&puzzle->work_model, 0, sizeof(puzzle->work_model));
    puzzle->tables.size = 0;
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
    if (b->resize && (b->count != 1 || b->grids.data))
        return 0;
    scratch = sky_scratch_size(b->resize ? 1 : b->max_solutions);
    if (!scratch)
        return 0;
    slots = scratch / sizeof(t_solution);
    if (!product(slots, cells, grid_stride))
        return 0;
    const sky_buffer buffers[] = {descriptor, progress, b->workspace, b->scratch,
        b->clues, b->givens, b->results, b->grids, b->work, b->micro, b->budgets,
        b->domains};
    if (!buffer_ok(b->budgets, b->count, sizeof(sky_budget), _Alignof(sky_budget), 1)
        || !buffer_ok(b->workspace, 1, sizeof(t_solver_state),
                _Alignof(t_solver_state), 0))
        return 0;
    if (b->budgets.data)
        for (size_t row = 0; row < b->count; ++row)
            if (!budget_ok(b->workspace.data,
                    ((const sky_budget *)b->budgets.data)[row]))
                return 0;
    return buffer_ok(b->scratch, 1, scratch, _Alignof(t_solution), 0)
        && buffer_ok(b->clues, b->count, 4 * b->size, 1, 0)
        && buffer_ok(b->givens, b->count, cells, 1, 1)
        && buffer_ok(b->results, b->count, sizeof(sky_result),
                _Alignof(sky_result), 0)
        && buffer_ok(b->grids, b->count, *grid_stride, 1, 1)
        && (!b->domains.data || b->max_solutions == 0)
        && buffer_ok(b->domains, b->count, cells * sizeof(uint16_t),
                _Alignof(uint16_t), 1)
        && (!b->work.data || (sky_capabilities() & SKY_WORK))
        && (!b->micro.data || (sky_capabilities() & SKY_MICRO))
        && buffer_ok(b->work, b->count, WORK_COUNT * sizeof(uint64_t),
                _Alignof(uint64_t), 1)
        && buffer_ok(b->micro, b->count, 4 * WORK_COUNT * sizeof(uint64_t),
                _Alignof(uint64_t), 1)
        && disjoint(buffers, sizeof(buffers) / sizeof(*buffers));
}

static int bind_scratch(t_solver_state *p, const sky_batch *b)
{
    uint64_t capacity = b->max_solutions;
    if (b->resize && capacity > b->scratch.bytes / sizeof(t_solution))
        capacity = b->scratch.bytes / sizeof(t_solution);
    if (!bind_solution_storage(p, capacity, b->scratch.data, b->scratch.bytes))
        return 0;
    if (b->resize)
        allow_solution_growth(p, b->max_solutions, b->resize);
    return 1;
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
    work_reset(&p->work);
    if (!bind_scratch(p, b) || !init_puzzle_bound(p, (int)n))
        return 0;
    for (i = 0; i < 4 * n; ++i)
        set_puzzle_clue(p, (int)i, clues[i]);
    if (givens)
        memcpy(p->run.given_grid, givens, n * n);
    return !check_rule_violations(p);
}

static void snapshot(const t_solver_state *p, const sky_batch *b, size_t row)
{
    size_t i;
    if (b->work.data)
        for (i = 0; i < WORK_COUNT; ++i)
            ((uint64_t *)b->work.data)[row * WORK_COUNT + i] = work_get(&p->work, i);
#ifdef WORK_MICRO_TIMING
    if (b->micro.data)
        for (i = 0; i < WORK_COUNT; ++i)
        {
            unsigned long long values[4];
            size_t j;
            work_micro_get(&p->work, i, values);
            for (j = 0; j < 4; ++j)
                ((uint64_t *)b->micro.data)[(row * WORK_COUNT + i) * 4 + j]
                    = values[j];
        }
#endif
}

/* Copy the row's budget so a concurrent writer cannot change it after
 * validation; a budget that fails the recheck marks the row INVALID. */
static int row_budget(const sky_batch *b, size_t row, t_search_budget *budget)
{
    sky_budget copy = {0, 0};
    if (b->budgets.data)
        memcpy(&copy, (const sky_budget *)b->budgets.data + row, sizeof(copy));
    budget->main_nodes = copy.main_node_limit;
    budget->work_seconds = copy.work_seconds;
    return budget_ok(b->workspace.data, copy);
}

/* A budget trip keeps the stored solutions. The checkpoint is skipped once
 * the solution limit is reached. A work budget used up after the last
 * checkpoint also reports TIMEOUT. A stop that races a checkpoint trip wins;
 * a stop arriving after the search finished leaves the status alone. */
static uint32_t row_status(const t_solver_state *p)
{
    if (p->run.is_out_of_memory)
        return SKY_OUT_OF_MEMORY;
    if (p->timeout.cancelled
        || (p->timeout.tripped && search_stop_requested(&p->stop)))
        return SKY_CANCELLED;
    if (search_timeout_expired(&p->timeout))
        return SKY_TIMEOUT;
    if (solution_limit_reached(p))
        return SKY_LIMIT;
    return SKY_COMPLETE;
}

static void copy_domains(const t_solver_state *p, const sky_batch *b, size_t row)
{
    int i, size = p->run.size, cells = p->run.squared_size;
    uint16_t *domains = (uint16_t *)b->domains.data + row * (size_t)cells;
    for (i = 0; i < cells; ++i)
        domains[i] = (uint16_t)get_solution_digits(p, i / size, i % size);
}

/* Hand a scratch that could grow back to the caller, with packed solutions. */
static void return_scratch(const t_solver_state *p, sky_batch *b, uint64_t stored)
{
    size_t cells = p->run.squared_size;
    uint8_t *packed = (uint8_t *)p->run.solutions;
    uint64_t i;
    for (i = 1; i < stored; ++i)
        memmove(packed + i * cells, p->run.solutions[i].values, cells);
    b->scratch.data = p->run.solutions;
    if (p->run.storage_capacity > b->scratch.bytes / sizeof(t_solution))
        b->scratch.bytes = p->run.storage_capacity * sizeof(t_solution);
}

static void solve_row(sky_batch *b, size_t row, size_t grid_stride)
{
    t_solver_state *p = b->workspace.data;
    sky_result *r = (sky_result *)b->results.data + row;
    uint64_t start = b->timing ? now_ns() : 0;
    uint64_t setup_end, solve_end;
    t_search_budget budget;
    size_t i;
    if (!row_budget(b, row, &budget) || !initialize(p, b, row))
    {
        r->status = SKY_INVALID;
        p->run.solutions = NULL;
        return;
    }
    search_timeout_set_budget(&p->timeout, &budget);
    setup_end = b->timing ? now_ns() : 0;
    solve_puzzle(p);
    solve_end = b->timing ? now_ns() : 0;
    r->status = row_status(p);
    if (start == UINT64_MAX || setup_end == UINT64_MAX || solve_end == UINT64_MAX
        || start > setup_end || setup_end > solve_end)
        r->status = SKY_ERROR;
    else
    {
        r->setup_ns = setup_end - start;
        r->solve_ns = solve_end - setup_end;
    }
#ifdef WORK_MICRO_TIMING
    if (work_micro_clock_failed(&p->work))
        r->status = SKY_ERROR;
#endif
    r->solutions_found = p->run.solutions_found;
    r->nodes = p->run.nodes_visited;
    r->clue_checks = p->run.clue_checks;
    r->cells_checked = p->run.cells_checked;
    r->stored = p->run.max_solutions == 0 && p->run.solutions_found > 0
        ? 1 : p->run.solutions_found;
    if (b->grids.data)
        for (i = 0; i < r->stored; ++i)
            memcpy((uint8_t *)b->grids.data + row * grid_stride
                + i * p->run.squared_size, p->run.solutions[i].values,
                p->run.squared_size);
    if (b->domains.data)
        copy_domains(p, b, row);
    if (b->resize)
        return_scratch(p, b, r->stored);
    snapshot(p, b, row);
    p->run.solutions = NULL;
}

int sky_solve_batch(sky_batch *b, size_t *processed)
{
    size_t row, grid_stride;
    t_solver_state *puzzle;

    if (!valid_batch(b, processed, &grid_stride))
        return -1;
    *processed = 0;
    if (!b->count)
        return 0;
    memset(b->results.data, 0, b->count * sizeof(sky_result));
    if (b->domains.data)
        memset(b->domains.data, 0,
            b->count * b->size * b->size * sizeof(uint16_t));
    if (b->work.data)
        memset(b->work.data, 0, b->count * WORK_COUNT * sizeof(uint64_t));
    if (b->micro.data)
        memset(b->micro.data, 0, b->count * WORK_COUNT * 4 * sizeof(uint64_t));
    puzzle = b->workspace.data;
    for (row = 0; row < b->count && !search_stop_requested(&puzzle->stop); ++row)
    {
        solve_row(b, row, grid_stride);
        /* Volatile: a watcher in another thread follows the progress. */
        *(volatile size_t *)processed = row + 1;
    }
    return 0;
}
