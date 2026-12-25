/* Line support against its definitions, on every line of size 1 to 3 and on
 * random ones above: domains of any digits, clues from 0 (none) to the size.
 *
 * - It keeps every (cell, digit) pair that some permutation obeying the
 *   domains and the clues has, and reports a line infeasible only if there
 *   is none (brute force over the permutations).
 * - It keeps exactly the pairs of the relaxation it documents (line_support.h),
 *   computed here state by state: around the tallest building, each side is a
 *   sequence of digits below it in which a building may count twice; k cells
 *   reach at least digit k - 1, and one side's tallest is the second tallest
 *   digit. A side that may end in all its states keeps every digit if the
 *   tallest building has one place.
 * - A line of single candidates is decided exactly, also by the shorter check
 *   for full lines.
 * - has_lost is 0 only if the line keeps every candidate: the relaxation
 *   supports all, or every permutation obeys the clues.
 * - Its result is a fixed point: a second run changes nothing.
 * - is_open is 0 only if every permutation within the domains obeys the clues.
 * - The prepared tables hold the support of the empty line. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "line_support.h"
#include "spots.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;
static unsigned int g_rng = 2463534242u;
static int g_exact[MAX_SIZE], g_relaxed[MAX_SIZE];
static int g_found, g_free, g_obeying;
static int g_perm[MAX_SIZE];
static unsigned long g_cases, g_feasible, g_pruned;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

static int seen(const int *digits, int from, int step, int count)
{
    int top = -1, visible = 0;

    for (; count-- > 0; from += step)
        if (digits[from] > top)
        {
            top = digits[from];
            visible++;
        }
    return visible;
}

static void permute(const int *domain, int n, const int *clues, int k, int used)
{
    int digit, i;

    if (k == n)
    {
        g_free++;
        if ((clues[0] && seen(g_perm, 0, 1, n) != clues[0])
            || (clues[1] && seen(g_perm, n - 1, -1, n) != clues[1]))
            return;
        g_obeying++;
        for (i = 0; i < n; i++)
            g_exact[i] |= 1 << g_perm[i];
        return;
    }
    for (digit = 0; digit < n; digit++)
        if (!(used >> digit & 1) && domain[k] >> digit & 1)
        {
            g_perm[k] = digit;
            permute(domain, n, clues, k + 1, used | 1 << digit);
        }
}

/* The states (top digit, count) after k cells of a side: reach[k][top][count]
 * from the clue on, and back[k][top][count] if the remaining cells of the side
 * can bring it to one of the wanted final states. */
typedef struct
{
    int n, cells;
    int digits[MAX_SIZE];
    char reach[MAX_SIZE][MAX_SIZE][MAX_SIZE + 1];
    char back[MAX_SIZE][MAX_SIZE][MAX_SIZE + 1];
} t_side;

static void step(t_side *s, int k, int back, int *support)
{
    int top, count, digit, to, seen_now;

    for (top = 0; top < s->n; top++)
        for (count = 1; count <= k; count++)
            for (digit = 0; s->reach[k][top][count] && digit < s->n - 1; digit++)
            {
                to = digit > top ? digit : top;
                seen_now = count + (digit > top);
                if (digit == top || !(s->digits[k] >> digit & 1) || to < k)
                    continue;
                if (!back)
                    s->reach[k + 1][to][seen_now] = 1;
                else if (s->back[k + 1][to][seen_now])
                {
                    s->back[k][top][count] = 1;
                    support[k] |= 1 << digit;
                }
            }
}

static void reach_side(t_side *s)
{
    int k, digit;

    memset(s->reach, 0, sizeof(s->reach));
    memset(s->back, 0, sizeof(s->back));
    for (digit = 0; s->cells && digit < s->n - 1; digit++)
        s->reach[1][digit][1] = s->digits[0] >> digit & 1;
    for (k = 1; k < s->cells; k++)
        step(s, k, 0, NULL);
}

/* Whether the side ends with the clue's count; second: with, 1, or without,
 * 0, the second tallest digit. */
static int wanted(t_side *s, int clue, int second, int mark)
{
    int top, count, any = 0;

    if (!s->cells)
        return !second && clue <= 1;
    for (top = 0; top < s->n; top++)
        for (count = 1; count <= s->cells; count++)
            if (s->reach[s->cells][top][count] && (!clue || count == clue - 1)
                && (top == s->n - 2) == second)
            {
                any = 1;
                s->back[s->cells][top][count] |= mark;
            }
    return any;
}

static void side_support(t_side *s, int *support)
{
    int k, digit;

    for (k = s->cells - 1; k > 0; k--)
        step(s, k, 1, support);
    for (digit = 0; s->cells && digit < s->n - 1; digit++)
        support[0] |= s->back[1][digit][1] << digit;
}

/* Whether the side may end in every state it can reach. */
static int is_free(const t_side *s)
{
    int top, count;

    for (top = 0; s->cells && top < s->n; top++)
        for (count = 1; count <= s->cells; count++)
            if (s->reach[s->cells][top][count]
                != s->back[s->cells][top][count])
                return 0;
    return 1;
}

static void relax(const int *domain, int n, const int *clues)
{
    static t_side sides[2];
    int support[2][MAX_SIZE];
    int place, i, a, b, ok[2][2], is_fixed, places = 0;

    for (place = 0; place < n; place++)
        places += domain[place] >> (n - 1) & 1;
    is_fixed = places == 1;
    for (place = 0; place < n; place++)
    {
        if (!(domain[place] >> (n - 1) & 1))
            continue;
        memset(support, 0, sizeof(support));
        for (i = 0; i < 2; i++)
        {
            sides[i].n = n;
            sides[i].cells = i ? n - 1 - place : place;
            for (a = 0; a < sides[i].cells; a++)
                sides[i].digits[a] = domain[i ? n - 1 - a : a];
            reach_side(&sides[i]);
            ok[i][0] = wanted(&sides[i], clues[i], 0, 0);
            ok[i][1] = wanted(&sides[i], clues[i], 1, 0);
        }
        if (n > 1 && !(ok[0][1] && (ok[1][0] || ok[1][1]))
            && !(ok[1][1] && (ok[0][0] || ok[0][1])))
            continue;
        if (n == 1 && !(ok[0][0] && ok[1][0]))
            continue;
        g_found = 1;
        g_relaxed[place] |= 1 << (n - 1);
        for (i = 0; i < 2; i++)
        {
            if (ok[1 - i][0] || ok[1 - i][1])
                wanted(&sides[i], clues[i], 1, 1);
            if (ok[1 - i][1])
                wanted(&sides[i], clues[i], 0, 1);
            side_support(&sides[i], support[i]);
            for (a = 0; is_fixed && is_free(&sides[i])
                && a < sides[i].cells; a++)
                support[i][a] = sides[i].digits[a] & ((1 << (n - 1)) - 1);
        }
        for (a = 0; a < place; a++)
            g_relaxed[a] |= support[0][a];
        for (b = 0; b < n - 1 - place; b++)
            g_relaxed[n - 1 - b] |= support[1][b];
    }
}

/* Line 1 (the second column) or line n (the first row), for the strides. */
static int solve(const int *domain, int n, const int *clues, int line,
    t_line_support *result)
{
    t_node_state *node = &g_puzzle.run.nodes[0];
    int i, digit, view = line >= n, missing = (1 << n) - 1;

    g_puzzle.run.cur_node = node;
    memset(node, 0, sizeof(*node));
    for (i = 0; i < n; i++)
    {
        missing &= ~domain[i];
        for (digit = 0; digit < n; digit++)
            if (domain[i] >> digit & 1)
                node->parts[get_part(digit, i)].layers[view][line - view * n]
                    |= g_puzzle.tables.spots[digit][i];
    }
    if (missing)
        return 0;
    g_puzzle.run.clues[line][0] = clues[0];
    g_puzzle.run.clues[line][1] = clues[1];
    return find_line_support(&g_puzzle, line, result);
}

static int cell_support(const t_line_support *result, int n, int cell)
{
    int digit, digits = 0;

    for (digit = 0; digit < n; digit++)
        digits |= !!(result->kept[get_part(digit, cell)]
            & g_puzzle.tables.spots[digit][cell]) << digit;
    return digits;
}

static void fail(const char *what, const int *domain, int n, const int *clues)
{
    int i;

    fprintf(stderr, "%s: size %d clues %d %d domains", what, n, clues[0], clues[1]);
    for (i = 0; i < n; i++)
        fprintf(stderr, " %03x", domain[i]);
    fprintf(stderr, "\n");
    exit(1);
}

static void check(const int *domain, int n, const int *clues)
{
    t_line_support result, again;
    int i, support[MAX_SIZE], feasible, single = 1, placeable = 0, digits = 0, pruned = 0;
    int line = n > 1 ? (g_cases & 1 ? n : 1) : 0;

    memset(g_exact, 0, sizeof(g_exact));
    memset(g_relaxed, 0, sizeof(g_relaxed));
    g_found = g_free = g_obeying = 0;
    g_cases++;
    permute(domain, n, clues, 0, 0);
    relax(domain, n, clues);
    for (i = 0; i < n; i++)
    {
        single &= !(domain[i] & (domain[i] - 1));
        digits |= domain[i];
        placeable += domain[i] != 0;
    }
    feasible = solve(domain, n, clues, line, &result);
    if (g_obeying && !feasible)
        fail("feasible line rejected", domain, n, clues);
    if (digits == (1 << n) - 1 && placeable == n && feasible != g_found)
        fail("feasibility differs from the relaxation", domain, n, clues);
    if (single && feasible != (g_obeying > 0))
        fail("complete line misjudged", domain, n, clues);
    if (single && g_free && is_full_line_valid(&g_puzzle, line) != g_obeying)
        fail("full line misjudged", domain, n, clues);
    if (!feasible)
        return;
    g_feasible++;
    for (i = 0; i < n; i++)
        support[i] = cell_support(&result, n, i);
    for (i = 0; i < n; i++)
        pruned += support[i] != domain[i];
    g_pruned += pruned;
    if (!result.is_open && g_free != g_obeying)
        fail("line closed too early", domain, n, clues);
    if (!result.is_open && result.has_lost)
        fail("closed line loses digits", domain, n, clues);
    if (!result.is_open)
        return;
    if (!result.has_lost != !pruned)
        fail("has_lost is wrong", domain, n, clues);
    for (i = 0; i < n; i++)
    {
        if (g_exact[i] & ~support[i])
            fail("supported digit dropped", domain, n, clues);
        if (support[i] != g_relaxed[i])
            fail("support differs from the relaxation", domain, n, clues);
    }
    if (solve(support, n, clues, line, &again) && again.has_lost)
        fail("not a fixed point", domain, n, clues);
}

static void check_tables(int n)
{
    t_line_support result;
    int domain[MAX_SIZE], clues[2], i, digits;

    for (i = 0; i < n; i++)
        domain[i] = (1 << n) - 1;
    for (clues[0] = 0; clues[0] <= n; clues[0]++)
        for (clues[1] = 0; clues[1] <= n; clues[1]++)
        {
            memset(&result, 0, sizeof(result));
            digits = solve(domain, n, clues, 0, &result) ? -1 : 0;
            for (i = 0; i < n; i++)
                if (g_puzzle.tables.clue_digits[clues[0]][clues[1]][i]
                    != (cell_support(&result, n, i) & digits))
                    fail("clue_digits", domain, n, clues);
        }
}

static void exhaustive(int n)
{
    int domain[MAX_SIZE], clues[2], i;
    long code, total = 1, rest;

    for (i = 0; i < n; i++)
        total *= 1 << n;
    for (code = 0; code < total; code++)
        for (clues[0] = 0; clues[0] <= n; clues[0]++)
            for (clues[1] = 0; clues[1] <= n; clues[1]++)
            {
                rest = code;
                for (i = 0; i < n; i++, rest >>= n)
                    domain[i] = (int)(rest & ((1 << n) - 1));
                check(domain, n, clues);
            }
}

/* Around a random permutation, so that many cases are feasible. */
static void sample(int n, int runs)
{
    int domain[MAX_SIZE], perm[MAX_SIZE], clues[2], i, j, keep, density;

    while (runs-- > 0)
    {
        for (i = 0; i < n; i++)
        {
            j = next_rand(i + 1);
            perm[i] = perm[j];
            perm[j] = i;
        }
        density = next_rand(5);
        for (i = 0; i < n; i++)
        {
            keep = next_rand(20) ? 1 << perm[i] : 0;
            domain[i] = keep;
            for (j = 0; j < n; j++)
                domain[i] |= (next_rand(4) < density) << j;
        }
        clues[0] = next_rand(3) ? seen(perm, 0, 1, n) : next_rand(n + 1);
        clues[1] = next_rand(3) ? seen(perm, n - 1, -1, n) : next_rand(n + 1);
        check(domain, n, clues);
    }
}

/* Other lines of a batch can take all places of the tallest building. */
static void without_tallest(int n)
{
    static const int clues[3][2] = {{0, 0}, {2, 0}, {2, 2}};
    t_line_support result;
    int i, line = n + 1, cell, digit;

    for (i = 0; i < 3; i++)
    {
        g_puzzle.run.cur_node = &g_puzzle.run.nodes[0];
        memset(g_puzzle.run.cur_node, 0, sizeof(t_node_state));
        for (digit = 0; digit < n - 1; digit++)
            for (cell = 0; cell < n; cell++)
                g_puzzle.run.cur_node->parts[get_part(digit, cell)].layers[1][
                    line - n] |= g_puzzle.tables.spots[digit][cell];
        g_puzzle.run.clues[line][0] = clues[i][0];
        g_puzzle.run.clues[line][1] = clues[i][1];
        if (find_line_support(&g_puzzle, line, &result) || result.has_lost)
        {
            printf("n=%d: a line without the tallest building passed\n", n);
            exit(1);
        }
    }
}

int main(void)
{
    static const int runs[MAX_SIZE + 1] = {0, 0, 0, 0, 60000, 60000, 40000,
        15000, 4000, 1000};
    int n;

    for (n = 1; n <= MAX_SIZE; n++)
    {
        if (!init_puzzle(&g_puzzle, n, 1))
            return 2;
        check_tables(n);
        if (n < 4)
            exhaustive(n);
        sample(n, runs[n]);
        if (n > 1)
            without_tallest(n);
        free_solution_storage(&g_puzzle);
    }
    printf("%lu cases, %lu feasible, %lu cells pruned\n",
        g_cases, g_feasible, g_pruned);
    return g_feasible > 50000 && g_pruned > 50000 ? 0 : 3;
}
