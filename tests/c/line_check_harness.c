/* The clue checks of a line against their definitions, on every line of size 1
 * to 3 and on random ones above: domains of any digits with one place for the
 * tallest building, clues from 0 (none) to the size.
 *
 * - They keep every (cell, digit) pair that some permutation obeying the
 *   domains and the clues has, and reject a line only if there is none
 *   (brute force over the permutations).
 * - They keep exactly the pairs of the relaxation they document
 *   (clue_check.h), computed here state by state for each side: a sequence of
 *   digits below the tallest building in which a building may count twice; k
 *   cells reach at least digit k - 1.
 * - A clue is settled exactly if its side ends with the right count in every
 *   state it can reach. Its side then keeps every digit, and every
 *   permutation within the domains obeys it.
 * - A line of single candidates is decided exactly.
 * - has_lost says whether a candidate was removed; it is removed in all views.
 * - A side without a clue is left alone, also if a cell is empty.
 * - While only the tallest building is placed, a side whose clue is not below
 *   wait_clue is left alone too, and stays open.
 * - A side with one cell is settled without a check: the root leaves it a clue
 *   of 2, and the search for singles a digit.
 * - The result is a fixed point: a second run changes nothing.
 * - The prepared tables hold what the clues leave of the empty line, over all
 *   places of the tallest building. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "line_check.h"
#include "spots.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;
static unsigned int g_rng = 2463534242u;
static int g_exact[MAX_SIZE], g_relaxed[MAX_SIZE];
static int g_free, g_obeying, g_settled[2];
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

/* Marks the final states with the clue's count; sets is_free if these are all
 * there are. */
static int wanted(t_side *s, int clue, int *is_free)
{
    int top, count, any = 0;

    *is_free = 1;
    if (!s->cells)
        return clue <= 1;
    for (top = 0; top < s->n; top++)
        for (count = 1; count <= s->cells; count++)
        {
            if (!s->reach[s->cells][top][count])
                continue;
            if (clue && count != clue - 1)
                *is_free = 0;
            else
                any = s->back[s->cells][top][count] = 1;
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

/* Adds what the relaxation leaves with the tallest building at the place. A
 * clue without a side to check is closed from the start. */
static int relax(const int *domain, int n, const int *clues, int place)
{
    static t_side sides[2];
    int support[2][MAX_SIZE];
    int i, a;

    memset(support, 0, sizeof(support));
    for (i = 0; i < 2; i++)
    {
        sides[i].n = n;
        sides[i].cells = i ? n - 1 - place : place;
        for (a = 0; a < sides[i].cells; a++)
            sides[i].digits[a] = domain[i ? n - 1 - a : a];
        reach_side(&sides[i]);
        if (!wanted(&sides[i], clues[i], &g_settled[i]) && clues[i])
            return 0;
        side_support(&sides[i], support[i]);
        for (a = 0; (g_settled[i] || !clues[i]) && a < sides[i].cells; a++)
            support[i][a] = sides[i].digits[a] & ((1 << (n - 1)) - 1);
    }
    for (a = 0; a < n; a++)
        g_relaxed[a] |= a < place ? support[0][a]
            : a > place ? support[1][n - 1 - a] : 1 << (n - 1);
    return 1;
}

/* Column or row 1 (0 for size 1), as they are stored differently. */
static void set_line(const int *domain, int n, const int *clues, int line)
{
    t_node_state *node = &g_puzzle.run.nodes[0];
    int i, digit, view, other = line >= n;
    t_candidate c;
    t_spot spot;

    g_puzzle.run.cur_node = node;
    memset(node, 0, sizeof(*node));
    for (i = 0; i < n * n; i++)
        for (view = 0; view < VIEW_COUNT; view++)
        {
            digit = i % n;
            c.at[other] = line - other * n;
            c.at[!other] = i / n;
            c.at[DIGIT] = digit;
            spot = get_spot(c, view);
            if (domain[i / n] >> digit & 1)
                node->parts[get_part(spot.y, spot.x)].layers[view][spot.layer]
                    |= g_puzzle.tables.spots[spot.y][spot.x];
        }
    for (i = 0; i < 2; i++)
    {
        g_puzzle.run.clues[line][i] = clues[i];
        node->open_clues |= (t_u64)(clues[i] > 1) << (line + i * CLUE_SHIFT);
    }
}

/* The digits of a cell, which must be the same in all views. */
static int get_line_digits(int n, int line, int cell)
{
    int digit, view, count, digits = 0, other = line >= n;
    t_candidate c;
    t_spot spot;

    for (digit = 0; digit < n; digit++)
    {
        c.at[other] = line - other * n;
        c.at[!other] = cell;
        c.at[DIGIT] = digit;
        for (view = count = 0; view < VIEW_COUNT; view++)
        {
            spot = get_spot(c, view);
            count += !!(g_puzzle.run.cur_node->parts[get_part(spot.y, spot.x)]
                .layers[view][spot.layer] & g_puzzle.tables.spots[spot.y][spot.x]);
        }
        if (count % VIEW_COUNT)
            return -1;
        digits |= (count > 0) << digit;
    }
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

static void check(const int *domain, int n, const int *given)
{
    int i, place = 0, single = 1, digits = 0, pruned = 0, has_lost = 0;
    int feasible, found, line = n > 1 ? (g_cases & 1 ? n + 1 : 1) : 0;
    int is_open, is_alone = next_rand(2), clues[2], waits[2], cells_of[2];
    t_u64 before, cells;

    memset(g_exact, 0, sizeof(g_exact));
    memset(g_relaxed, 0, sizeof(g_relaxed));
    g_free = g_obeying = 0;
    g_cases++;
    while (!(domain[place] >> (n - 1) & 1))
        place++;
    cells_of[0] = place;
    cells_of[1] = n - 1 - place;
    for (i = 0; i < 2; i++)
    {
        waits[i] = is_alone && cells_of[i] != 1
            && given[i] >= g_puzzle.tables.wait_clue;
        clues[i] = waits[i] ? 0 : given[i];
        if (cells_of[i] == 1 && given[i] > 1 && (given[i] > 2
                || !(domain[i ? n - 1 : 0] & ((1 << (n - 1)) - 1))))
            return;
    }
    permute(domain, n, clues, 0, 0);
    /* The root rules out a clue of 1 with cells before the tallest building. */
    if ((clues[0] == 1 && place) || (clues[1] == 1 && place < n - 1))
        return;
    found = relax(domain, n, clues, place);
    for (i = 0; i < n; i++)
    {
        single &= !(domain[i] & (domain[i] - 1));
        digits |= domain[i];
    }
    set_line(domain, n, given, line);
    g_puzzle.run.cur_node->open_cells[line] = is_alone ? n - 1 : n;
    before = g_puzzle.run.clue_checks;
    cells = g_puzzle.run.cells_checked;
    feasible = check_line(&g_puzzle, line, &has_lost);
    if (g_puzzle.run.clue_checks - before > (t_u64)((clues[0] > 1 && cells_of[0] != 1)
            + (clues[1] > 1 && cells_of[1] != 1)))
        fail("too many checks", domain, n, clues);
    if (g_puzzle.run.cells_checked - cells > (t_u64)(n - 1))
        fail("too many cells", domain, n, clues);
    if (feasible != found)
        fail("feasibility differs from the relaxation", domain, n, clues);
    if (g_obeying && !feasible)
        fail("feasible line rejected", domain, n, clues);
    if (single && digits == (1 << n) - 1 && feasible != (g_obeying > 0))
        fail("complete line misjudged", domain, n, clues);
    if (!feasible)
        return;
    g_feasible++;
    for (i = 0; i < 2; i++)
    {
        is_open = g_puzzle.run.cur_node->open_clues >> (line + i * CLUE_SHIFT) & 1;
        if (is_open != (waits[i] || (clues[i] > 1 && !g_settled[i])))
            fail("clue wrongly open or closed", domain, n, clues);
    }
    if (!(g_puzzle.run.cur_node->open_clues) && g_free != g_obeying)
        fail("line closed too early", domain, n, clues);
    for (i = 0; i < n; i++)
    {
        digits = get_line_digits(n, line, i);
        if (digits < 0)
            fail("views differ", domain, n, clues);
        if (g_exact[i] & ~digits)
            fail("supported digit dropped", domain, n, clues);
        if (i != place && digits != g_relaxed[i])
            fail("digits differ from the relaxation", domain, n, clues);
        pruned += digits != domain[i];
    }
    g_pruned += pruned;
    if (has_lost != (pruned > 0))
        fail("has_lost is wrong", domain, n, clues);
    has_lost = 0;
    if (!check_line(&g_puzzle, line, &has_lost) || has_lost)
        fail("not a fixed point", domain, n, clues);
}

static void check_tables(int n)
{
    int domain[MAX_SIZE], clues[2], i;

    for (i = 0; i < n; i++)
        domain[i] = (1 << n) - 1;
    for (clues[0] = 0; clues[0] <= n; clues[0]++)
        for (clues[1] = 0; clues[1] <= n; clues[1]++)
        {
            memset(g_relaxed, 0, sizeof(g_relaxed));
            for (i = 0; i < n; i++)
                relax(domain, n, clues, i);
            for (i = 0; i < n; i++)
                if (g_puzzle.tables.clue_digits[clues[0]][clues[1]][i]
                    != g_relaxed[i])
                    fail("clue_digits", domain, n, clues);
        }
}

/* Leaves the tallest building one of its places; 0 if it has none. */
static int fix_tallest(int *domain, int n, int choice)
{
    int i, places[MAX_SIZE], count = 0;

    for (i = 0; i < n; i++)
        if (domain[i] >> (n - 1) & 1)
            places[count++] = i;
    for (i = 0; i < count; i++)
        if (i != choice % count)
            domain[places[i]] &= ~(1 << (n - 1));
    return count > 0;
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
                if (fix_tallest(domain, n, (int)code))
                    check(domain, n, clues);
            }
}

/* Around a random permutation, so that many cases are feasible. */
static void sample(int n, int runs)
{
    int domain[MAX_SIZE], perm[MAX_SIZE] = {0}, clues[2], i, j, keep, density;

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
        for (i = 0; i < n; i++)
            if (perm[i] != n - 1)
                domain[i] &= ~(1 << (n - 1));
        if (fix_tallest(domain, n, 0))
            check(domain, n, clues);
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
        free_solution_storage(&g_puzzle);
    }
    printf("%lu cases, %lu feasible, %lu cells pruned\n",
        g_cases, g_feasible, g_pruned);
    return g_feasible > 50000 && g_pruned > 50000 ? 0 : 3;
}
