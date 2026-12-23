/* Controlled CPU-time measurements of the C operations underlying work counters.
 * The same optimized solver sources are linked; timers surround many repeated
 * operations. This harness intentionally varies call counts and data lengths.
 */
#include "node_selection.h"
#include "puzzle_init.h"
#include "size_tables.h"
#include "value_probe.h"
#include "prune_check_constr.h"
#include "grid_availability.h"
#include "cell_bounds.h"
#include "entropy.h"
#include "params_config.h"
#include "constraint_checking.h"
#include "grid_manipulation.h"
#include "grid_update.h"
#include "singles_queue.h"
#include "grid_interface.h"
#include "check_node_validity.h"
#include "push_dirty_constraints.h"
#include "solution_storage.h"
#include "work_instrumentation.h"
#include "fixed_cells.h"
#include <limits.h>
#include <stdio.h>
#include "search_timeout.h"
#include <string.h>
#include <stdlib.h>

static t_solver_state puzzle;
static t_node_state node;

static void unfix_cell(t_node_state *state, int cell)
{
    state->domain.fixed[cell >> 6] &= ~((t_u64)1 << (cell & 63));
}
static volatile unsigned long long sink;

static void barrier(void *p)
{
    __asm__ __volatile__("" : : "g"(p) : "memory");
}

/* The normal timing binary stays uninstrumented. A second, instrumented
 * run checks actual loop counts before accepting the timing measurements.
 */
static void check_work_units(const char *label, t_work_counter counter,
                             unsigned long long before,
                             unsigned long long expected)
{
#ifdef WORK_INSTRUMENTED
    unsigned long long after = work_get(&puzzle.work, counter);
    if (after < before || after - before != expected)
    {
        fprintf(stderr, "Work unit mismatch for %s: expected %llu, got %llu\n",
                label, expected, after >= before ? after - before : 0ULL);
        exit(3);
    }
#else
    (void)label;
    (void)counter;
    (void)before;
    (void)expected;
#endif
}

static double clock_seconds(void)
{
    double seconds = search_timeout_cpu_seconds();
    if (seconds < 0.0)
    {
        fprintf(stderr, "Process CPU clock failed\n");
        exit(3);
    }
    return seconds;
}

static void emit_individual(const char *name, int round, long long units,
                            double start)
{
    double duration = clock_seconds() - start;
    if (duration <= 0.0)
        duration = 0.0;
    printf("WORK_BENCH v1 kind=individual counter=%s round=%d"
           " units=%lld cpu_seconds=%.12f\n",
           name, round, units, duration);
}

/* Totals are 64-bit: size-9 line support records 2304 placements per pass,
 * which overflows int once escalated repeats pass ~932k. */
static void emit_affine(const char *name, int round, long long calls,
                        long long volume, double start)
{
    double duration = clock_seconds() - start;
    if (duration <= 0.0)
        duration = 0.0;
    printf("WORK_BENCH v1 kind=affine section=%s round=%d calls=%lld"
           " volume=%lld cpu_seconds=%.12f\n",
           name, round, calls, volume, duration);
}

/* One assignment or removal through domain propagation, on the bench node. */
static void micro_update(t_grid_op op, int cell, int val)
{
    t_grid_update update;

    update.cell_idx = cell;
    update.val = val;
    update_domains(&node, op, &update, 1);
}

static void prepare(int size)
{
    int i, j;
    puzzle.run.size = size;
    puzzle.run.squared_size = size * size;
    /* Earlier experiments edit the maps. */
    puzzle.tables.size = 0;
    prepare_size_tables(&puzzle);
    node.solver = &puzzle;
    node.size = size;
    puzzle.run.cur_node = &node;
    for (i = 0; i < size * size; i++)
    {
        node.domain.valid_val_bmps[i] = (1 << size) - 1;
        unfix_cell(&node, i);
    }
    /* Line-digit position masks start full, as in a fresh root node. */
    for (i = 0; i < 2 * size; i++)
        for (j = 0; j < size; j++)
            node.domain.constrs.positions[i][j] = (t_u16)((1 << size) - 1);
    init_grid_entropy(&node);
    barrier(&node);
}

static void benchmark_affine(int repeats, int round)
{
    int n, i;
    double start;
    int idx[9] = {0};

    for (n = 0; n <= 9; n += 3)
    {
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            copy_indices(&puzzle.work, idx,
                         puzzle.tables.line_cells[0], n);
            barrier(idx);
            sink += (unsigned long long)idx[0];
        }
        emit_affine("index_copy_call", round, repeats,
                    repeats * n, start);
        if (n == 0)
            emit_individual("index_copy_call", round, repeats, start);
    }
}

static void bench_setup(int repeats, int round)
{
    int i;
    double start;
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        node.domain.valid_val_bmps[i % 49] = 0x7f;
        barrier(&node);
    }
    emit_individual("setup_cell", round, repeats, start);
}

/* Repeated genuine clue-bound checks with independently varied line size:
 * one clue, full domains, so every cell is scanned. The first point
 * measures call overhead, with zero scanned cells.
 */
static void bench_constraint_affine(int repeats, int round)
{
    int n, i;
    double start;
    t_constraint_pair *pair = &puzzle.run.constraint_pairs[0];

    for (n = 0; n <= 9; n += 3)
    {
        puzzle.run.size = n;
        node.size = n;
        pair->fwd_val = n > 0 ? n : 1;
        pair->bwd_val = 0;
        for (i = 0; i < n; i++)
        {
            puzzle.tables.line_cells[0][i] = i;
            unfix_cell(&node, i);
            node.domain.valid_val_bmps[i] = (1 << n) - 1;
        }
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            sink += (unsigned long long)check_line_clues(&puzzle, 0);
            barrier(pair);
        }
        emit_affine("constraint_check_call", round, repeats,
                    repeats * n, start);
        if (n == 0)
        {
            unsigned long long before = work_get(&puzzle.work, WORK_CONSTRAINT_CHECK_CALL);
            unsigned long long cells = work_get(&puzzle.work, WORK_CONSTRAINT_CHECK_CELL);
            start = clock_seconds();
            for (i = 0; i < repeats; i++)
            {
                sink += (unsigned long long)check_line_clues(&puzzle, 0);
                barrier(pair);
            }
            emit_individual("constraint_check_call", round, repeats, start);
            check_work_units("constraint_check_call", WORK_CONSTRAINT_CHECK_CALL,
                             before, repeats);
            check_work_units("constraint_check_zero_cells",
                             WORK_CONSTRAINT_CHECK_CELL, cells, 0);
        }
    }
    prepare(7);
}

/* Paired timing: real assignment versus its independently counted nested
 * invalidations and queue operations. Both paths include the same node reset.
 * The residual estimates assignment-only bookkeeping and is a small fraction
 * of either path, so the two paths are timed in short interleaved batches
 * (alternating which runs first) and the residual is the median per-batch
 * difference: clock drift between the paths cancels and a pre-empted batch
 * cannot dominate. Gross and nested totals are retained for inspection.
 */
#define ASSIGNMENT_BATCH 1000
#define ASSIGNMENT_MAX_BATCHES (4000000 / ASSIGNMENT_BATCH)

static t_node_state assignment_clean;
static double assignment_diffs[ASSIGNMENT_MAX_BATCHES];

static int compare_doubles(const void *a, const void *b)
{
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

static void check_assignment_batch(const char *path, int units,
                                   int assignments,
                                   unsigned long long before[4])
{
    unsigned long long n = (unsigned long long)units;
    char label[64];

    snprintf(label, sizeof(label), "%s_assignment", path);
    check_work_units(label, WORK_ASSIGNMENT, before[0],
                     assignments ? n : 0ULL);
    snprintf(label, sizeof(label), "%s_invalidation_attempts", path);
    check_work_units(label, WORK_DOMAIN_INVALIDATION_ATTEMPT, before[1], 0ULL);
    snprintf(label, sizeof(label), "%s_domain_invalidations", path);
    check_work_units(label, WORK_DOMAIN_INVALIDATION, before[2], 18ULL * n);
    snprintf(label, sizeof(label), "%s_dirty_enqueues", path);
    check_work_units(label, WORK_DIRTY_CONSTRAINT_ENQUEUE, before[3], 2ULL * n);
}

static void snapshot_assignment_counters(unsigned long long before[4])
{
    before[0] = work_get(&puzzle.work, WORK_ASSIGNMENT);
    before[1] = work_get(&puzzle.work, WORK_DOMAIN_INVALIDATION_ATTEMPT);
    before[2] = work_get(&puzzle.work, WORK_DOMAIN_INVALIDATION);
    before[3] = work_get(&puzzle.work, WORK_DIRTY_CONSTRAINT_ENQUEUE);
}

/* Control: the bulk removals, enqueues and drain of the real path, without
 * the assignment itself (admissibility check, value write, counters). The
 * assigned cell stays unset; the drain finds no singles in either path.
 */
static double time_nested_batch(int units)
{
    unsigned long long before[4];
    double start, seconds;
    int i;

    snapshot_assignment_counters(before);
    start = clock_seconds();
    for (i = 0; i < units; i++)
    {
        node = assignment_clean;
        drop_other_values(&node, 0, 1);
        drop_line_peers(&node, 0, 0, 1);
        drop_line_peers(&node, 7, 0, 1);
        push_dirty_constraints(&node, 0);
        drain_singles(&node);
        barrier(&node);
        sink += (unsigned long long)node.domain.num_unset;
    }
    seconds = clock_seconds() - start;
    if (node.domain.is_invalid || node.dirty_lines != ((1u << 0) | (1u << 7)))
    {
        fprintf(stderr, "Nested assignment control invalid state\n");
        exit(3);
    }
    check_assignment_batch("nested_control", units, 0, before);
    return seconds;
}

static double time_gross_batch(int units)
{
    unsigned long long before[4];
    double start, seconds;
    int i;

    snapshot_assignment_counters(before);
    start = clock_seconds();
    for (i = 0; i < units; i++)
    {
        node = assignment_clean;
        micro_update(GRID_ASSIGN, 0, 1);
        barrier(&node);
        sink += (unsigned long long)get_cell_value(&node, 0);
    }
    seconds = clock_seconds() - start;
    if (get_cell_value(&node, 0) != 1 || node.domain.num_unset != 48
        || node.domain.is_invalid || node.dirty_lines != ((1u << 0) | (1u << 7)))
    {
        fprintf(stderr, "Assignment microbenchmark invalid final state\n");
        exit(3);
    }
    check_assignment_batch("assignment", units, 1, before);
    return seconds;
}

static void bench_assignment(int repeats, int round)
{
    int i, j, batches, units, done;
    double gross, nested, gross_seconds, nested_seconds, net_seconds;

    prepare(7);
    node.domain.num_unset = 49;
    node.domain.is_invalid = 0;
    node.domain.is_complete = 0;
    node.dirty_lines = 0;
    for (i = 0; i < 14; i++)
    {
        set_puzzle_clue(&puzzle, i, 0);
        set_puzzle_clue(&puzzle, i + 14, 0);
        for (j = 0; j < 7; j++)
            node.domain.constrs.positions[i][j] = 0x7f;
    }
    set_puzzle_clue(&puzzle, 0, 1);
    set_puzzle_clue(&puzzle, 14, 1);
    assignment_clean = node;

    batches = (repeats + ASSIGNMENT_BATCH - 1) / ASSIGNMENT_BATCH;
    gross_seconds = 0.0;
    nested_seconds = 0.0;
    done = 0;
    for (i = 0; i < batches; i++)
    {
        units = repeats - done < ASSIGNMENT_BATCH ? repeats - done
                                                  : ASSIGNMENT_BATCH;
        if (i % 2 == 0)
        {
            nested = time_nested_batch(units);
            gross = time_gross_batch(units);
        }
        else
        {
            gross = time_gross_batch(units);
            nested = time_nested_batch(units);
        }
        gross_seconds += gross;
        nested_seconds += nested;
        /* Per-unit difference, so a shorter final batch weighs the same. */
        assignment_diffs[i] = (gross - nested) / units;
        done += units;
    }
    qsort(assignment_diffs, (size_t)batches, sizeof(double), compare_doubles);
    net_seconds = (batches % 2 ? assignment_diffs[batches / 2]
                   : 0.5 * (assignment_diffs[batches / 2 - 1]
                            + assignment_diffs[batches / 2])) * repeats;
    printf("WORK_BENCH v1 kind=individual counter=assignment round=%d"
           " units=%d cpu_seconds=%.12f gross_cpu_seconds=%.12f"
           " nested_cpu_seconds=%.12f timing_scope=paired_residual"
           " nested_invalidation_attempts_per_unit=0"
           " nested_domain_invalidations_per_unit=18"
           " nested_dirty_enqueues_per_unit=2\n",
           round, repeats, net_seconds, gross_seconds, nested_seconds);
    prepare(7);
}

static void bench_constraint_subtasks(int repeats, int round)
{
    int i;
    double start;
    t_vis_scan scan;

    /* One unset cell (candidates 1-7) of a size-7 line, first from its clue. */
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        memset(&scan, 0, sizeof(scan));
        scan.work = &puzzle.work;
        scan.fwd_lb = 1;
        scan_cell(&scan, 0x71, 7);
        barrier(&scan);
        sink += (unsigned long long)scan.mub;
    }
    emit_individual("constraint_check_unset_cell", round, repeats, start);
    for (i = 0; i < 28; i++)
        set_puzzle_clue(&puzzle, i, i == 0);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        node.dirty_lines = 0;
        push_dirty_constraints(&node, 0);
        barrier(&node.dirty_lines);
        sink += (unsigned long long)node.dirty_lines;
    }
    emit_individual("dirty_constraint_enqueue", round, repeats, start);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        node.dirty_lines = 1;
        check_node_validity(&puzzle);
        barrier(&node.dirty_lines);
        sink += (unsigned long long)node.dirty_lines;
    }
    emit_individual("dirty_constraint_entry", round, repeats, start);
    node.domain.is_invalid = 1;
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        micro_update(GRID_REMOVE, 0, 1);
        barrier(&node);
    }
    emit_individual("domain_invalidation_attempt", round, repeats, start);
    node.domain.is_invalid = 0;
    prepare(7);
}

/* Exact line support (#85) with full domains and left clue 2. A pass visits
 * every reachable set short of the full one, and scans the free positions of
 * those whose counts can still meet the clue; the ratio of scans to visits
 * changes with n. The tables are put back between the timed passes, which
 * costs little next to a pass. Forward visits are
 * dp_candidate_check with dp_prefix_candidate_scan placements, backward
 * visits propagate_dp_update with dp_suffix_candidate_scan placements. The
 * two visit counters are equal in every solver call that runs the backward
 * pass, so only these timed experiments can split their merged regression
 * coefficient. */
static t_line_support g_bench_ls;

/* Free positions scanned by a pass over the sets of the last forward run. */
static int dp_scans(const t_line_support *ls, int n)
{
    int i, p, scans;

    scans = 0;
    for (i = 0; i < ls->first[n]; i++)
        for (p = 0; p < n; p++)
            if (ls->fwd[ls->queue[i]])
                scans += !((ls->queue[i] >> p) & 1);
    return scans;
}

static void bench_dp_affine(int repeats, int round)
{
    t_u16 positions[9];
    int clues[2] = {2, 0};
    int n, i, j, writes, scans, updates;
    double start;
    unsigned long long before_call, before_volume;
    static t_u64 reached[1 << MAX_SIZE];
    size_t table;

    g_bench_ls.work = &puzzle.work;
    for (n = 3; n <= 9; n += 2)
    {
        /* One write per height: its position set. */
        writes = n;
        for (j = 0; j < n; j++)
            positions[j] = (t_u16)((1 << n) - 1);
        before_call = work_get(&puzzle.work, WORK_DP_INIT_CALL);
        before_volume = work_get(&puzzle.work, WORK_DP_INIT_WRITE);
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            line_support_setup(&g_bench_ls, positions, n, clues);
            barrier(&g_bench_ls);
        }
        emit_affine("dp_init_call", round, repeats,
                    (long long)writes * repeats, start);
        check_work_units("dp_init_call", WORK_DP_INIT_CALL, before_call, repeats);
        check_work_units("dp_init_write", WORK_DP_INIT_WRITE, before_volume,
                         (unsigned long long)writes * repeats);
    }
    for (n = 2; n <= 9; n++)
    {
        for (j = 0; j < n; j++)
            positions[j] = (t_u16)((1 << n) - 1);
        line_support_setup(&g_bench_ls, positions, n, clues);
        if (!line_support_forward(&g_bench_ls))
        {
            fprintf(stderr, "line support benchmark line is infeasible\n");
            exit(3);
        }
        table = sizeof(t_u64) << n;
        memcpy(reached, g_bench_ls.fwd, table);
        scans = dp_scans(&g_bench_ls, n);
        updates = g_bench_ls.first[n];
        before_call = work_get(&puzzle.work, WORK_DP_CANDIDATE_CHECK);
        before_volume = work_get(&puzzle.work, WORK_DP_PREFIX_CANDIDATE_SCAN);
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            memset(g_bench_ls.fwd, 0, table);
            line_support_forward(&g_bench_ls);
            barrier(&g_bench_ls);
        }
        emit_affine("dp_candidate_check", round,
                    (long long)updates * repeats, (long long)scans * repeats,
                    start);
        check_work_units("dp_candidate_check", WORK_DP_CANDIDATE_CHECK,
                         before_call, (unsigned long long)updates * repeats);
        check_work_units("dp_prefix_candidate_scan", WORK_DP_PREFIX_CANDIDATE_SCAN,
                         before_volume, (unsigned long long)scans * repeats);
        before_call = work_get(&puzzle.work, WORK_DP_SUFFIX_CANDIDATE_SCAN);
        before_volume = work_get(&puzzle.work, WORK_PROPAGATE_DP_UPDATE);
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            memcpy(g_bench_ls.fwd, reached, table);
            line_support_backward(&g_bench_ls);
            barrier(&g_bench_ls);
        }
        emit_affine("dp_suffix_candidate_scan", round,
                    (long long)scans * repeats, (long long)updates * repeats,
                    start);
        check_work_units("dp_suffix_candidate_scan", WORK_DP_SUFFIX_CANDIDATE_SCAN,
                         before_call, (unsigned long long)scans * repeats);
        check_work_units("propagate_dp_update", WORK_PROPAGATE_DP_UPDATE,
                         before_volume, (unsigned long long)updates * repeats);
        memset(g_bench_ls.fwd, 0, table);
    }
}

static void bench_dp_scans(int repeats, int round)
{
    int i;
    int domains[9];
    t_u16 positions[9];
    int clues[2] = {1, 0};
    int cells[9];
    double start;
    unsigned long long before;

    prepare(7);
    node.domain.is_invalid = 0;
    for (i = 0; i < 7; i++)
    {
        /* The first cell is the tallest building; subsequent heights
         * stay below it, so clue 1 supports every remaining candidate.
         */
        domains[i] = (i == 0) ? 0x40 : 0x3f;
        unfix_cell(&node, i);
        node.domain.valid_val_bmps[i] = domains[i];
        cells[i] = i;
    }
    /* Height 7 sits at position 0, heights 1-6 anywhere else. */
    positions[6] = 0x01;
    for (i = 0; i < 6; i++)
        positions[i] = 0x7e;
    /* With complete support nothing is removed, so prune_unsupported
     * must not modify the puzzle between repetitions. */
    g_bench_ls.work = &puzzle.work;
    if (!line_support_solve(&g_bench_ls, positions, 7, clues))
    {
        fprintf(stderr, "line support benchmark line is infeasible\n");
        exit(3);
    }
    before = work_get(&puzzle.work, WORK_DP_PRUNE_VALUE_SCAN);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        if (prune_unsupported(&node, &g_bench_ls, cells) != 0
            || node.domain.is_invalid)
        {
            fprintf(stderr, "DP microbenchmark changed its domain state\n");
            exit(3);
        }
        barrier(&node);
    }
    /* One scan over the 7 heights finds no position that lost any. */
    check_work_units("dp_prune_value_scan", WORK_DP_PRUNE_VALUE_SCAN,
                     before, 7ULL * repeats);
    emit_individual("dp_prune_value_scan", round, 7LL * repeats, start);
}


/* Additional real solver operations that can become collinear under another
 * calibration seed. All paths check that their actual work units were seen
 * by the instrumented shadow executable, but the timing binary is native.
 * Counters with no meaningful active implementation in this workload remain
 * explicitly unbenchmarked rather than being given fabricated costs.
 */
static void bench_extra_counters(int repeats, int round)
{
    int i, j;
    double start;
    unsigned long long before;
    t_node_transition next;
    /* Not a constant to the compiler, which would drop the empty scan. */
    volatile unsigned int no_values = 0;

    /* A probing run with no due value scans every cell and probes none. */
    prepare(7);
    before = work_get(&puzzle.work, WORK_PROBE_SCAN);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        run_value_probes(&puzzle, no_values);
        barrier(&node);
    }
    check_work_units("probe_scan", WORK_PROBE_SCAN, before,
                     49ULL * (unsigned long long)repeats);
    emit_individual("probe_scan", round, 49LL * repeats, start);

    /* One selection on an open grid scores every cell. */
    node.domain.is_invalid = 0;
    node.domain.is_complete = 0;
    before = work_get(&puzzle.work, WORK_BASE_SCORE);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        try_select_transition(&puzzle, &next);
        barrier(&next);
        sink += (unsigned long long)next.cell_idx;
    }
    check_work_units("base_score", WORK_BASE_SCORE, before,
                     49ULL * (unsigned long long)repeats);
    emit_individual("base_score", round, 49LL * repeats, start);

    before = work_get(&puzzle.work, WORK_NODE_COPY);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        /* The same full-node copy performed by enter_search_child(). */
        puzzle.run.node_stack[1] = puzzle.run.node_stack[0];
        barrier(&puzzle.run.node_stack[1]);
        sink += (unsigned long long)puzzle.run.node_stack[1].size;
    }
    /* This copy is a real operation, but not the wrapper that increments
     * WORK_NODE_COPY; count the executed copies explicitly via loop size.
     */
    check_work_units("node_copy_is_not_instrumented_here",
                     WORK_NODE_COPY, before, 0);
    emit_individual("node_copy", round, repeats, start);

    before = work_get(&puzzle.work, WORK_SOLUTION_COPY);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        puzzle.run.sol_node_storage = node;
        barrier(&puzzle.run.sol_node_storage);
        sink += (unsigned long long)puzzle.run.sol_node_storage.size;
    }
    check_work_units("solution_copy_is_not_instrumented_here",
                     WORK_SOLUTION_COPY, before, 0);
    emit_individual("solution_copy", round, repeats, start);

    /* A successful domain invalidation with real bookkeeping, measured
     * inclusively. Reset a coherent state so each repetition is comparable.
     */
    prepare(7);
    for (i = 0; i < 14; i++)
        for (j = 0; j < 7; j++)
            node.domain.constrs.positions[i][j] = 0x7f;
    {
        t_node_state clean = node;
        before = work_get(&puzzle.work, WORK_DOMAIN_INVALIDATION);
        start = clock_seconds();
        for (i = 0; i < repeats; i++)
        {
            node = clean;
            micro_update(GRID_REMOVE, 0, 1);
            barrier(&node);
            sink += (unsigned long long)node.domain.valid_val_bmps[0];
        }
        check_work_units("domain_invalidation", WORK_DOMAIN_INVALIDATION,
                         before, (unsigned long long)repeats);
        emit_individual("domain_invalidation", round, repeats, start);
    }

    prepare(7);
}

int main(int argc, char **argv)
{
    int repeats, round;
    if (argc != 3 || sscanf(argv[1], "%d", &repeats) != 1 ||
        sscanf(argv[2], "%d", &round) != 1 || repeats < 1000 ||
        repeats > 4000000 || round < 0)
        return 2;
    prepare(7);
    benchmark_affine(repeats, round);
    bench_setup(repeats, round);
    bench_constraint_affine(repeats, round);
    bench_assignment(repeats, round);
    bench_constraint_subtasks(repeats, round);
    bench_dp_affine(repeats, round);
    bench_dp_scans(repeats, round);
    bench_extra_counters(repeats, round);
    if (sink == 0xFFFFFFFFFFFFFFFFULL)
        fprintf(stderr, "sink=%llu\n", sink);
    return 0;
}
