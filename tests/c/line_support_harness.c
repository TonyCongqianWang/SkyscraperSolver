/* Differential test of exact line support (#85) against brute force.
 *
 * The kernel takes and reports per-height position sets; the harness keeps
 * per-position domains and transposes at the boundary. It must report
 * exactly the (position, height) pairs that occur in some permutation of
 * the line respecting the cell domains and both clues
 * (0 = no clue), and infeasibility exactly when no such permutation exists.
 * A line without clues is left as it is (all-different alone is handled by
 * the singles propagation). Sizes 1-4 are exhaustive over every domain
 * vector (including empty domains) and every clue pair; larger sizes use a
 * deterministic pseudo-random sample with singleton, full and empty domains
 * mixed in.
 *
 * Every case also goes through the two shortcuts of the kernel. The line
 * table (line_table.h) must give the same exact support. The interval
 * relaxation (line_interval.h) must give exactly the support of its
 * definition, computed here state by state, which contains the exact one.
 *
 * Every case also runs the clue-bound check (check_line_clues) on the same
 * line. It is a relaxation, so it may accept a line with no valid
 * permutation, but it must never reject one that has one. On a line of
 * distinct singletons it is exact, and a clue of 1 (or of the size) must
 * fail at once when the nearest cell is not empty and cannot hold the
 * tallest (or the shortest) height.
 */
#include "constraint_checking.h"
#include "root_domain.h"
#include "line_interval.h"
#include "line_support.h"
#include "line_table.h"
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "solution_storage.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_line_support g_ls;
static t_line_support g_table;
static unsigned long long g_tabulated, g_relaxed;
static t_work_state g_work;
static t_solver_state g_puzzle;
static t_node_state g_node;
static int g_support[MAX_SIZE];
static int g_perm[MAX_SIZE];
static int g_feasible;
static unsigned long long g_cases, g_feasible_cases, g_clue_rejections;

static void enumerate(const int *dom, int n, const int *clues, int k, int used)
{
    int h, i, top, lc, rc;

    if (k == n)
    {
        for (top = 0, lc = 0, i = 0; i < n; i++)
            if (g_perm[i] > top) { top = g_perm[i]; lc++; }
        for (top = 0, rc = 0, i = n - 1; i >= 0; i--)
            if (g_perm[i] > top) { top = g_perm[i]; rc++; }
        if ((clues[0] && lc != clues[0]) || (clues[1] && rc != clues[1]))
            return;
        for (i = 0; i < n; i++)
            g_support[i] |= 1 << (g_perm[i] - 1);
        g_feasible = 1;
        return;
    }
    for (h = 1; h <= n; h++)
        if (!((used >> h) & 1) && ((dom[k] >> (h - 1)) & 1))
        {
            g_perm[k] = h;
            enumerate(dom, n, clues, k + 1, used | (1 << h));
        }
}

/* positions[h - 1]: positions whose domain admits h. */
static void to_positions(const int *dom, int n, t_u16 *positions)
{
    int h, p;

    for (h = 1; h <= n; h++)
    {
        positions[h - 1] = 0;
        for (p = 0; p < n; p++)
            if ((dom[p] >> (h - 1)) & 1)
                positions[h - 1] |= (t_u16)(1 << p);
    }
}

/* Heights (bit h - 1) the kernel supports at position p. */
static int kernel_support(int n, int p)
{
    int h, heights;

    heights = 0;
    for (h = 1; h <= n; h++)
        if ((g_ls.supp[h] >> p) & 1)
            heights |= 1 << (h - 1);
    return heights;
}

/* Every call must leave the forward table zeroed for the next one. */
static int solve(const int *dom, int n, const int *clues)
{
    t_u16 positions[MAX_SIZE];
    int feasible, i;

    to_positions(dom, n, positions);
    g_ls.work = &g_work;
    feasible = line_support_solve(&g_ls, positions, n, clues);
    for (i = 0; i < (1 << MAX_SIZE); i++)
        if (g_ls.fwd[i])
        {
            fprintf(stderr, "set %03x left in the forward table\n", i);
            exit(1);
        }
    return feasible;
}

static void fail(const char *what, const int *dom, int n, const int *clues)
{
    int i;

    fprintf(stderr, "%s mismatch n=%d clues=%d,%d\n", what, n, clues[0],
            clues[1]);
    for (i = 0; i < n; i++)
        fprintf(stderr, "  dom=%03x brute=%03x kernel=%03x\n", dom[i],
                g_support[i], kernel_support(n, i));
    exit(1);
}

/* check_line_clues on the line as line 0 of a solver state over cells
 * 0..n-1. */
static int clue_check(const int *dom, int n, const int *clues)
{
    t_constraint_pair *pair;
    int i;

    pair = &g_puzzle.run.constraint_pairs[0];
    g_puzzle.run.size = n;
    g_puzzle.run.cur_node = &g_node;
    g_node.size = n;
    pair->fwd_val = clues[0];
    pair->bwd_val = clues[1];
    for (i = 0; i < n; i++)
    {
        g_puzzle.tables.line_cells[0][i] = i;
        g_node.domain.valid_val_bmps[i] = (short)dom[i];
    }
    return check_line_clues(&g_puzzle, 0);
}

/* Whether the bound check must reject the line (g_feasible is set). */
static int clue_check_must_reject(const int *dom, int n, const int *clues)
{
    int i, seen, side, end;

    for (i = 0, seen = 0; i < n; i++)
    {
        if (dom[i] == 0 || (dom[i] & (dom[i] - 1)) || (seen & dom[i]))
            break;
        seen |= dom[i];
    }
    if (i == n)
        return !g_feasible;
    for (side = 0; side < 2; side++)
    {
        end = side ? dom[n - 1] : dom[0];
        if (end && clues[side] == 1 && !((end >> (n - 1)) & 1))
            return 1;
        if (end && n > 1 && clues[side] == n && !(end & 1))
            return 1;
    }
    return 0;
}

static void check_clue_bounds(const int *dom, int n, const int *clues)
{
    int accepted;

    accepted = clue_check(dom, n, clues);
    g_clue_rejections += !accepted;
    if (g_feasible && !accepted)
        fail("clue-check soundness", dom, n, clues);
    if (accepted && clue_check_must_reject(dom, n, clues))
        fail("clue-check bound", dom, n, clues);
}

/* The table's support of a covered line is the exact one. */
static void check_table(const int *dom, int n, const int *clues)
{
    t_u16 positions[MAX_SIZE];
    int feasible, h;

    if (n > LINE_TABLE_MAX_SIZE)
        return;
    if (g_table.table.size != n)
        init_line_table(&g_table.table, n);
    g_table.work = &g_work;
    g_table.size = n;
    if (!is_line_tabulated(&g_table, clues))
        return;
    g_tabulated++;
    to_positions(dom, n, positions);
    feasible = line_support_solve(&g_table, positions, n, clues);
    if (!!feasible != g_feasible)
        fail("table feasibility", dom, n, clues);
    for (h = 1; feasible && h <= n; h++)
        if (g_table.supp[h] != g_ls.supp[h])
            fail("table support", dom, n, clues);
}

/* The relaxation's states: the occupied interval and the seen counts, after
 * placing the tallest heights. A side without a clue keeps count 0. An
 * interval must be wide enough for the heights placed in it. */
typedef char t_reached[MAX_SIZE][MAX_SIZE][MAX_SIZE + 1][MAX_SIZE + 1];

/* Places the next height at p in state (l, r, a, b); 0 if a clue is exceeded. */
static int interval_step(const int *clues, int p, int *s)
{
    if (p < s[0])
    {
        s[0] = p;
        s[2] += clues[0] != 0;
    }
    else if (p > s[1])
    {
        s[1] = p;
        s[3] += clues[1] != 0;
    }
    else if (p == s[0] || p == s[1])
        return 0;
    return s[2] <= clues[0] && s[3] <= clues[1];
}

/* Marks the states of level k + 1 reached from level k (forward), or those
 * of level k that reach an alive one, recording the height's positions. */
static void interval_level(const int *dom, int n, const int *clues,
                           t_reached *level, t_reached *next, int *supp,
                           int height)
{
    int s[4], t[4], p, alive;

    for (s[0] = 0; s[0] < n; s[0]++)
    for (s[1] = s[0]; s[1] < n; s[1]++)
    for (s[2] = 0; s[2] <= clues[0]; s[2]++)
    for (s[3] = 0; s[3] <= clues[1]; s[3]++)
    {
        if (!(*level)[s[0]][s[1]][s[2]][s[3]])
            continue;
        alive = 0;
        for (p = 0; p < n; p++)
        {
            memcpy(t, s, sizeof(t));
            if (!((dom[p] >> (height - 1)) & 1) || !interval_step(clues, p, t)
                || t[1] - t[0] < n - height)
                continue;
            if (!supp)
                (*next)[t[0]][t[1]][t[2]][t[3]] = 1;
            else if ((*next)[t[0]][t[1]][t[2]][t[3]])
            {
                alive = 1;
                supp[height] |= 1 << p;
            }
        }
        if (supp)
            (*level)[s[0]][s[1]][s[2]][s[3]] = (char)alive;
    }
}

static int interval_reference(const int *dom, int n, const int *clues,
                              int *supp)
{
    static t_reached levels[MAX_SIZE + 1];
    int p, k, full;

    memset(levels, 0, sizeof(levels));
    memset(supp, 0, (MAX_SIZE + 1) * sizeof(*supp));
    for (p = 0; p < n; p++)
        if ((dom[p] >> (n - 1)) & 1)
            levels[1][p][p][clues[0] != 0][clues[1] != 0] = 1;
    for (k = 1; k < n; k++)
        interval_level(dom, n, clues, &levels[k], &levels[k + 1], NULL, n - k);
    /* Only a full line that shows both clues counts. */
    full = levels[n][0][n - 1][clues[0]][clues[1]];
    memset(levels[n], 0, sizeof(levels[n]));
    levels[n][0][n - 1][clues[0]][clues[1]] = (char)full;
    for (k = n - 1; k > 0; k--)
        interval_level(dom, n, clues, &levels[k], &levels[k + 1], supp, n - k);
    for (p = 0; p < n; p++)
        if (levels[1][p][p][clues[0] != 0][clues[1] != 0])
            supp[n] |= 1 << p;
    return full;
}

static void check_interval(const int *dom, int n, const int *clues)
{
    static t_line_support ls;
    int reference[MAX_SIZE + 1], feasible, h;
    t_u16 positions[MAX_SIZE];

    to_positions(dom, n, positions);
    for (h = 0; h < n; h++)
        if (!positions[h])
            return;
    if (n < 2 || !(clues[0] || clues[1]) || clues[0] + clues[1] > n + 1)
        return;
    g_relaxed++;
    ls.work = &g_work;
    ls.exact_max = 1;
    feasible = line_support_solve(&ls, positions, n, clues);
    if (!!feasible != interval_reference(dom, n, clues, reference))
        fail("interval feasibility", dom, n, clues);
    if (g_feasible && !feasible)
        fail("interval soundness", dom, n, clues);
    for (h = 1; feasible && h <= n; h++)
        if (ls.supp[h] != reference[h]
            || (g_feasible && (g_ls.supp[h] & ~ls.supp[h])))
            fail("interval support", dom, n, clues);
}

static void check(const int *dom, int n, const int *clues)
{
    int feasible, i;

    g_cases++;
    memset(g_support, 0, sizeof(g_support));
    g_feasible = 0;
    if (clues[0] || clues[1])
        enumerate(dom, n, clues, 0, 0);
    else
    {
        g_feasible = 1;
        memcpy(g_support, dom, (size_t)n * sizeof(int));
    }
    feasible = solve(dom, n, clues);
    g_feasible_cases += g_feasible;
    check_clue_bounds(dom, n, clues);
    if (feasible != g_feasible)
        fail("feasibility", dom, n, clues);
    check_table(dom, n, clues);
    check_interval(dom, n, clues);
    if (!feasible)
        return;
    for (i = 0; i < n; i++)
        if (kernel_support(n, i) != g_support[i])
            fail("support", dom, n, clues);
}

static void all_clues(const int *dom, int n)
{
    int clues[2];

    for (clues[0] = 0; clues[0] <= n; clues[0]++)
        for (clues[1] = 0; clues[1] <= n; clues[1]++)
            check(dom, n, clues);
}

static void exhaustive(int n)
{
    int dom[MAX_SIZE];
    long long code, total, c;
    int k, base;

    base = 1 << n;
    total = 1;
    for (k = 0; k < n; k++)
        total *= base;
    for (code = 0; code < total; code++)
    {
        c = code;
        for (k = 0; k < n; k++)
        {
            dom[k] = (int)(c % base);
            c /= base;
        }
        all_clues(dom, n);
    }
}

static unsigned int g_rng = 2463534242u;

static unsigned int next_rand(void)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return g_rng;
}

static void randomized(int n, int samples)
{
    int dom[MAX_SIZE], clues[2];
    int s, k, full, kind, density, x;

    full = (1 << n) - 1;
    for (s = 0; s < samples; s++)
    {
        density = 30 + (int)(next_rand() % 60);
        for (k = 0; k < n; k++)
        {
            kind = (int)(next_rand() % 16);
            dom[k] = 0;
            if (kind == 0)
                dom[k] = full;
            else if (kind == 1)
                dom[k] = 1 << (next_rand() % (unsigned int)n);
            else if (kind != 2 || s % 64 != 0)
                for (x = 0; x < n; x++)
                    if ((int)(next_rand() % 100) < density)
                        dom[k] |= 1 << x;
        }
        clues[0] = (int)(next_rand() % (unsigned int)(n + 1));
        clues[1] = (int)(next_rand() % (unsigned int)(n + 1));
        check(dom, n, clues);
    }
}

/* Lines built around a random permutation: its clues (one sometimes left
 * out) and its heights stay admissible, so the line is always feasible,
 * with extra candidates whose support the kernel must decide. */
static void feasible_biased(int n, int samples)
{
    int dom[MAX_SIZE], perm[MAX_SIZE], clues[2];
    int s, k, j, t, seen, density;

    for (s = 0; s < samples; s++)
    {
        for (k = 0; k < n; k++)
            perm[k] = k + 1;
        for (k = n - 1; k > 0; k--)
        {
            j = (int)(next_rand() % (unsigned int)(k + 1));
            t = perm[k]; perm[k] = perm[j]; perm[j] = t;
        }
        clues[0] = 0;
        clues[1] = 0;
        for (k = 0, seen = 0; k < n; k++)
            if (perm[k] > seen) { seen = perm[k]; clues[0]++; }
        for (k = n - 1, seen = 0; k >= 0; k--)
            if (perm[k] > seen) { seen = perm[k]; clues[1]++; }
        if (next_rand() % 4 == 0)
            clues[next_rand() % 2] = 0;
        density = (int)(next_rand() % 80);
        for (k = 0; k < n; k++)
        {
            dom[k] = 1 << (perm[k] - 1);
            for (j = 0; j < n; j++)
                if ((int)(next_rand() % 100) < density)
                    dom[k] |= 1 << j;
        }
        check(dom, n, clues);
        if (!g_feasible)
        {
            fprintf(stderr, "feasible-biased line reported infeasible\n");
            exit(1);
        }
    }
}

/* One workspace with the line size and clues changing on every call. */
static void workspace_reuse(void)
{
    int i;

    for (i = 0; i < 400; i++)
    {
        randomized(2 + i % 8, 1);
        feasible_biased(9 - i % 7, 1);
    }
}

/* #85: left clue 3 rules out a first cell of 1 but keeps 4. */
static void counterexample(void)
{
    const int dom[6] = {0x09, 0x22, 0x0C, 0x30, 0x03, 0x28};
    const int clues[2] = {3, 0};

    if (!solve(dom, 6, clues)
        || (kernel_support(6, 0) & 0x01) || !(kernel_support(6, 0) & 0x08))
    {
        fprintf(stderr, "counterexample from #85 not pruned exactly\n");
        exit(1);
    }
    check(dom, 6, clues);
}

/* The bounds the search starts from, on an empty grid with one clued line:
 * they keep every supported position, and reject nothing the line allows.
 * With one clue they already leave the height its exact positions, except
 * that a clue of 2 also keeps size - 1 from the second cell. */
static void clue_bound_masks(int n)
{
    static t_solver_state puzzle;
    const t_node_state *node;
    int clues[2], h, bound, exact, feasible;
    t_u16 full[MAX_SIZE];

    for (h = 0; h < n; h++)
        full[h] = (t_u16)((1 << n) - 1);
    for (clues[0] = 0; clues[0] <= n; clues[0]++)
        for (clues[1] = 0; clues[1] <= n; clues[1]++)
        {
            if (!init_puzzle(&puzzle, n, 1))
                exit(1);
            set_puzzle_clue(&puzzle, 0, clues[0]);
            set_puzzle_clue(&puzzle, n, clues[1]);
            init_root_domain(&puzzle);
            node = puzzle.run.cur_node;
            g_ls.work = &g_work;
            feasible = line_support_solve(&g_ls, full, n, clues);
            for (h = 1; feasible && h <= n; h++)
            {
                bound = node->domain.constrs.positions[0][h - 1];
                exact = clues[0] || clues[1] ? g_ls.supp[h] : full[h - 1];
                if (node->domain.is_invalid || (exact & ~bound)
                    || ((!clues[0] || !clues[1]) && bound != exact
                        && !(h == n - 1 && clues[0] + clues[1] == 2)))
                {
                    fprintf(stderr, "clue bound n=%d clues=%d,%d height %d: "
                            "%03x, supported %03x\n", n, clues[0], clues[1],
                            h, bound, exact);
                    exit(1);
                }
            }
            free_solution_storage(&puzzle);
        }
}

int main(void)
{
    int n;
    static const int samples[MAX_SIZE + 1] = {0, 0, 0, 0, 0, 20000, 20000,
                                              8000, 3000, 1000};

    counterexample();
    for (n = 1; n <= MAX_SIZE; n++)
        clue_bound_masks(n);
    for (n = 1; n <= 4; n++)
        exhaustive(n);
    for (n = 5; n <= MAX_SIZE; n++)
        randomized(n, samples[n]);
    for (n = 2; n <= MAX_SIZE; n++)
        feasible_biased(n, samples[n] / 4 + 500);
    workspace_reuse();
    /* The case stream is deterministic, so this pins the check's strength:
     * a weaker (still sound) bound would reject fewer lines. The stream
     * comes from the fixed-seed 32-bit xorshift in next_rand(), not libc
     * rand(), so the count is the same on every platform. If the case
     * generator or the check's strength changes on purpose, run the
     * harness and copy the new count from its stderr message here. */
    if (g_clue_rejections != 1063257ull)
    {
        fprintf(stderr, "clue check rejected %llu lines, expected 1063257\n",
                g_clue_rejections);
        exit(1);
    }
    if (!g_tabulated || !g_relaxed)
        return 1;
    printf("line support differential cases: %llu (%llu feasible, "
           "%llu rejected by the clue check)\n",
           g_cases, g_feasible_cases, g_clue_rejections);
    return 0;
}
