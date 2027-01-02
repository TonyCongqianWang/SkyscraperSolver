/* Controlled wall-clock measurements of the C operations underlying work counters.
 * The same optimized solver sources are linked; timers surround many repeated
 * operations. The affine sections intentionally vary the volume per call, by
 * the puzzle size.
 */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "solution_storage.h"
#include "root_domain.h"
#include "candidates.h"
#include "placement.h"
#include "clue_check.h"
#include "line_check.h"
#include "puzzle_solver.h"
#include "node_selection.h"
#include "work_instrumentation.h"
#include "monotonic_clock.h"
#include <stdio.h>
#include <stdlib.h>

static t_solver_state puzzle;
static t_node_state clean;
static volatile unsigned long long sink;

static void barrier(void *p)
{
    __asm__ __volatile__("" : : "g"(p) : "memory");
}

static void fail(const char *message)
{
    fprintf(stderr, "%s\n", message);
    exit(3);
}

/* The normal timing binary stays uninstrumented. A second, instrumented
 * run checks actual counts before accepting the timing measurements.
 */
static void check_work_units(const char *label, t_work_counter counter,
                             unsigned long long expected)
{
#ifdef WORK_INSTRUMENTED
    if (work_get(&puzzle.work, counter) != expected)
    {
        fprintf(stderr, "Work unit mismatch for %s: expected %llu, got %llu\n",
                label, expected, work_get(&puzzle.work, counter));
        exit(3);
    }
#else
    (void)label;
    (void)counter;
    (void)expected;
#endif
}

static double clock_seconds(void)
{
    unsigned long long ns;
    if (!monotonic_nanoseconds(&ns))
        fail("Monotonic clock failed");
    return (double)ns / 1e9;
}

static double elapsed(double start)
{
    double duration = clock_seconds() - start;
    return duration > 0.0 ? duration : 0.0;
}

static void emit_individual(const char *name, int round, long long units,
                            double seconds)
{
    printf("WORK_BENCH v1 kind=individual counter=%s round=%d"
           " units=%lld seconds=%.12f\n", name, round, units, seconds);
}

static void emit_affine(const char *name, int round, long long calls,
                        long long volume, double seconds)
{
    printf("WORK_BENCH v1 kind=affine section=%s round=%d calls=%lld"
           " volume=%lld seconds=%.12f\n", name, round, calls, volume, seconds);
}

/* The root of an empty puzzle. */
static void prepare(int size)
{
    free_solution_storage(&puzzle);
    if (!init_puzzle(&puzzle, size, 1))
        fail("Invalid benchmark size");
    init_root_domain(&puzzle);
    work_reset(&puzzle.work);
    clean = *puzzle.run.cur_node;
}

static void bench_setup(int repeats, int round)
{
    int i;
    double start;

    prepare(7);
    start = clock_seconds();
    for (i = 0; i < repeats / 49; i++)
    {
        init_root_domain(&puzzle);
        barrier(&puzzle);
    }
    emit_individual("setup_cell", round, repeats / 49 * 49LL, elapsed(start));
    check_work_units("setup_cell", WORK_SETUP_CELL, repeats / 49 * 49ULL);
}

/* The cells that the experiments report per call. */
static int clue_check_cells(int size)
{
    return size - 1;
}

static int selection_cells(int size)
{
    return size;
}

/* The solver counts clue checks and selections in the callers of the functions
 * timed below, so its counts are compared with the reported cells here: for a
 * clue of 2 with the tallest building at the other end of the line, and for the
 * selections in an empty puzzle.
 */
static void check_solver_units(int size)
{
#ifdef WORK_INSTRUMENTED
    int has_lost;

    prepare(size);
    puzzle.run.clues[0][0] = 2;
    init_root_domain(&puzzle);
    puzzle.tables.wait_clue = MAX_SIZE + 1;
    place_candidate(&puzzle, (t_candidate){{0, size - 1, size - 1}});
    work_reset(&puzzle.work);
    check_line(&puzzle, 0, &has_lost);
    check_work_units("constraint_check_call", WORK_CONSTRAINT_CHECK_CALL, 1);
    check_work_units("constraint_check_cell", WORK_CONSTRAINT_CHECK_CELL,
                     clue_check_cells(size));
    prepare(size);
    solve_puzzle(&puzzle);
    if (!work_get(&puzzle.work, WORK_SELECTION_CALL))
        fail("The empty puzzle needs no selection");
    check_work_units("selection_cell", WORK_SELECTION_CELL,
                     selection_cells(size)
                     * work_get(&puzzle.work, WORK_SELECTION_CALL));
#else
    (void)size;
#endif
}

/* A clue of 2 on all cells of a line but its tallest building, all empty. */
static void bench_clue_check(int size, int repeats, int round)
{
    t_clue_side side = {0};
    int i;
    double start;

    side.digits = (BYTE_ONES >> 8 * (MAX_SIZE - size))
        * ((1ULL << (size - 1)) - 1);
    side.step = 1;
    side.cell_count = clue_check_cells(size);
    side.clue = 2;
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        barrier(&side);
        if (!check_clue(&side))
            fail("Benchmark side is infeasible");
        barrier(&side);
    }
    emit_affine("constraint_check_call", round, repeats,
                (long long)repeats * clue_check_cells(size), elapsed(start));
}

/* The choice of a branch and the copy of the node it is tried in. */
static void bench_selection(int size, int repeats, int round)
{
    int i;
    double start;

    prepare(size);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        sink += select_choice(&puzzle).at[COLUMN];
        puzzle.run.cur_node[1] = puzzle.run.cur_node[0];
        barrier(&puzzle);
    }
    emit_affine("selection_call", round, repeats,
                (long long)selection_cells(size) * repeats, elapsed(start));
}

/* Seconds of the node copies that precede a timed update. */
static double copy_seconds(int repeats)
{
    int i;
    double start = clock_seconds();

    for (i = 0; i < repeats; i++)
    {
        *puzzle.run.cur_node = clean;
        barrier(&puzzle);
    }
    return elapsed(start);
}

/* A cell placed on an empty grid, after size digits were removed elsewhere. */
static void bench_assignment(int size, int repeats, int round)
{
    long long removed = (long long)size * repeats;
    int i, k;
    double start, seconds;

    prepare(size);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        *puzzle.run.cur_node = clean;
        for (k = 0; k < size; k++)
            remove_candidate(&puzzle, (t_candidate){{k, i % size, k}},
                VIEW_COUNT);
        place_candidate(&puzzle, (t_candidate){{i % size,
                i / size % size, i % size}});
        barrier(&puzzle);
    }
    seconds = elapsed(start) - copy_seconds(repeats);
    emit_affine("assignment", round, repeats, removed,
                seconds > 0.0 ? seconds : 0.0);
    check_work_units("assignment", WORK_ASSIGNMENT, repeats);
    check_work_units("domain_invalidation", WORK_DOMAIN_INVALIDATION, removed);
}

/* The extra cost over ordinary selection, on an empty size-9 grid.
 * Every digit is available, so exactly HARD_DIGITS scans are made. */
static void bench_hard_selection(int repeats, int round)
{
    int i;
    double start, normal, extra;
    long long lines = (long long)repeats * HARD_DIGITS * 2 * MAX_SIZE;

    prepare(MAX_SIZE);
    puzzle.run.dead_ends = 0;
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        sink += select_choice(&puzzle).at[COLUMN];
        barrier(&puzzle);
    }
    normal = elapsed(start);
    puzzle.run.dead_ends = puzzle.tables.restart_dead_ends;
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        sink += select_choice(&puzzle).at[COLUMN];
        barrier(&puzzle);
    }
    extra = elapsed(start) - normal;
    puzzle.run.dead_ends = 0;
    emit_individual("hard_selection_line", round, lines, extra > 0 ? extra : 0);
    check_work_units("hard_selection_line", WORK_HARD_SELECTION_LINE, lines);
}

/* Scan a grid without singles, then inspect a line with both clues closed.
 * Neither loop performs a placement or a visibility walk. */
static void bench_scans(int repeats, int round)
{
    int i, lost = 0;
    double start;

    prepare(MAX_SIZE);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        sink += place_singles(&puzzle);
        barrier(&puzzle);
    }
    emit_individual("single_scan", round, repeats, elapsed(start));
    check_work_units("single_scan", WORK_SINGLE_SCAN, repeats);
    place_candidate(&puzzle, (t_candidate){{0, MAX_SIZE - 1, MAX_SIZE - 1}});
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        sink += check_line(&puzzle, 0, &lost);
        barrier(&puzzle);
    }
    emit_individual("line_inspection", round, repeats, elapsed(start));
    check_work_units("line_inspection", WORK_LINE_INSPECTION, repeats);
    check_work_units("constraint_check_call", WORK_CONSTRAINT_CHECK_CALL, 0);
}

static void bench_solution(int repeats, int round)
{
    int i;
    double start;

    prepare(9);
    start = clock_seconds();
    for (i = 0; i < repeats; i++)
    {
        store_solution(&puzzle);
        barrier(&puzzle);
    }
    emit_individual("solution_copy", round, repeats, elapsed(start));
    check_work_units("solution_copy", WORK_SOLUTION_COPY, repeats);
}

int main(int argc, char **argv)
{
    int repeats, round, size;

    if (argc != 3 || sscanf(argv[1], "%d", &repeats) != 1 ||
        sscanf(argv[2], "%d", &round) != 1 || repeats < 1000 ||
        repeats > 4000000 || round < 0)
        return 2;
    bench_setup(repeats, round);
    for (size = 3; size <= MAX_SIZE; size++)
    {
        check_solver_units(size);
        bench_clue_check(size, repeats, round);
        bench_selection(size, repeats, round);
        bench_assignment(size, repeats, round);
    }
    bench_hard_selection(repeats, round);
    bench_scans(repeats, round);
    bench_solution(repeats, round);
    free_solution_storage(&puzzle);
    return 0;
}
