/* The branching choice against its definition (node_selection.h), place by
 * place: the highest digit that is not placed everywhere, at the place with the
 * best score. Also the priors, against all permutations of a line. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "candidate_access.h"
#include "root_domain.h"
#include "node_selection.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;
static unsigned int g_rng = 2463534242u;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

/* How many permutations have a digit at a place, by clues, 0 for any. */
static int g_ways[MAX_SIZE + 1][MAX_SIZE + 1][MAX_SIZE][MAX_SIZE];
static int g_totals[MAX_SIZE + 1][MAX_SIZE + 1];

static int count_seen(const int *line, int size, int first, int step)
{
    int i, tallest = -1, seen = 0;

    for (i = 0; i < size; i++)
        if (line[first + i * step] > tallest)
        {
            tallest = line[first + i * step];
            seen++;
        }
    return seen;
}

static void count_permutations(int *line, int size, int place, int used)
{
    int i, k, a, b;

    for (i = 0; place < size && i < size; i++)
        if (!(used >> i & 1))
        {
            line[place] = i;
            count_permutations(line, size, place + 1, used | 1 << i);
        }
    if (place < size)
        return;
    for (i = 0; i < 4; i++)
    {
        a = i & 1 ? count_seen(line, size, 0, 1) : 0;
        b = i & 2 ? count_seen(line, size, size - 1, -1) : 0;
        g_totals[a][b]++;
        for (k = 0; k < size; k++)
            g_ways[a][b][line[k]][k]++;
    }
}

/* Values that are almost halfway may be rounded either way. */
static void check_priors(int size)
{
    int line[MAX_SIZE], i, a, b, digit, place, log, linear;
    double exact;

    memset(g_ways, 0, sizeof(g_ways));
    memset(g_totals, 0, sizeof(g_totals));
    count_permutations(line, size, 0, 0);
    for (i = 0; i < (size + 1) * (size + 1) * size * size; i++)
    {
        place = i % size;
        digit = i / size % size;
        b = i / (size * size) % (size + 1);
        a = i / (size * size * (size + 1));
        log = g_puzzle.tables.priors[a * (MAX_SIZE + 1) + b]
            .at[PRIOR_LOG][digit][place];
        linear = g_puzzle.tables.priors[a * (MAX_SIZE + 1) + b]
            .at[PRIOR_LINEAR][digit][place];
        if (!g_totals[a][b])
        {
            assert(log == 0 && linear == 0);
            continue;
        }
        exact = 24 + 4 * log2(0.001 + (double)g_ways[a][b][digit][place] * size
                / g_totals[a][b]);
        exact = fmin(37, fmax(0, exact));
        assert(fabs(log - exact) < 0.502);
        assert(linear == (int)rint(255 * exp2((log - 37) / 4.0)));
    }
}

static int prior(int line, int digit, int place, int kind)
{
    return g_puzzle.tables.priors[g_puzzle.run.clues[line][0] * (MAX_SIZE + 1)
        + g_puzzle.run.clues[line][1]].at[kind][digit][place];
}

static int cell_prior(int row, int column, int digit, int kind)
{
    int a = prior(column, digit, row, kind);
    int b = prior(g_puzzle.run.size + row, digit, column, kind);

    return kind == PRIOR_LOG ? a + b : a * b >> 8;
}

static int is_place(int row, int column, int digit)
{
    t_candidate candidate = {{column, row, digit}};

    return is_unplaced(&g_puzzle, DIGIT, candidate)
        && has_candidate(&g_puzzle, DIGIT, candidate);
}

/* The part of a line's score that all of the digit's places in it share. */
static int score_line(int line, int digit, const int *counts)
{
    int size = g_puzzle.run.size, view = line >= size, index = line - view * size;
    int i, row, column, pairs = 0, sum = 0, exponent;

    for (i = 0; i < size; i++)
    {
        row = view == ROW ? index : i;
        column = view == ROW ? i : index;
        if (!is_place(row, column, digit))
            continue;
        pairs += counts[view == ROW ? column : size + row] == 2;
        sum += cell_prior(row, column, digit, PRIOR_LINEAR);
    }
    sum |= 1;
    exponent = (int)floor(log2(sum));
    return 2 * (counts[line] == 2 ? 1 : counts[line]) + pairs + (pairs + 1) / 2
        + g_puzzle.run.failures[line] / SCORE_UNIT
        - (4 * exponent + (4 * sum >> exponent) - 4);
}

static int score_steps(int line, int place)
{
    static const int steps[MAX_SIZE] = {-2, -2, -1, 0, 0, 0, 1, 2, 2};
    t_u64 open = g_puzzle.run.cur_node->open_clues >> line;

    return steps[place] * ((int)(open >> CLUE_SHIFT & 1) - (int)(open & 1));
}

static void check(int size)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int counts[MAX_LINE_COUNT] = {0}, open[MAX_LINE_COUNT] = {0};
    int lines[MAX_LINE_COUNT], i, row, column, digit = -1, order;
    int score, best = -1, best_order = 0, chosen = -1;
    t_candidate choice;

    for (i = 0; i < size * size; i++)
        if (is_unplaced(&g_puzzle, DIGIT, candidate_of(size, i, 0)))
        {
            open[i % size]++;
            open[size + i / size]++;
        }
    for (i = 0; i < 2 * size; i++)
    {
        assert(node->open_cells[i] == open[i]);
        assert((node->unfilled_lines >> i & 1) == (open[i] > 0));
    }
    for (i = 0; i < size * size * size; i++)
        if (is_place(i / size % size, i % size, i / (size * size)))
            digit = i / (size * size);
    for (i = 0; i < size * size; i++)
        if (is_place(i / size, i % size, digit))
        {
            counts[i % size]++;
            counts[size + i / size]++;
        }
    for (i = 0; i < 2 * size; i++)
        lines[i] = score_line(i, digit, counts);
    for (i = 0; i < size * size; i++)
    {
        row = i / size;
        column = i % size;
        if (!is_place(row, column, digit))
            continue;
        score = SCORE_BASE + cell_prior(row, column, digit, PRIOR_LOG)
            + lines[column] + lines[size + row] + score_steps(column, row)
            + score_steps(size + row, column);
        assert(score > 0);
        score &= 255;
        /* The last row and column of size 9 come after the other cells. */
        order = i + (row == 8) * 100 + (column == 8 && row < 8) * 200;
        if (score > best || (score == best && order < best_order))
        {
            best = score;
            best_order = order;
            chosen = i;
        }
    }
    choice = select_choice(&g_puzzle);
    i = choice.at[ROW] * size + choice.at[COLUMN];
    if (i != chosen || choice.at[DIGIT] != digit)
    {
        fprintf(stderr, "size %d: chose cell %d digit %d, expected %d %d\n",
            size, i, choice.at[DIGIT], chosen, digit);
        exit(1);
    }
}

/* The clues of a random grid, half of them or all, as random ones would hardly
 * ever leave anything to choose. */
static void set_clues(int size)
{
    int orders[3][MAX_SIZE], line[MAX_SIZE];
    int i, k, other, swapped, keep = next_rand(4);

    for (i = 0; i < 3 * size; i++)
        orders[i / size][i % size] = i % size;
    for (i = 0; i < 3 * size; i++)
    {
        other = next_rand(size);
        swapped = orders[i / size][i % size];
        orders[i / size][i % size] = orders[i / size][other];
        orders[i / size][other] = swapped;
    }
    for (i = 0; i < 2 * size; i++)
    {
        for (k = 0; k < size; k++)
            line[k] = orders[2][(orders[i < size][i % size]
                    + orders[i >= size][k]) % size];
        g_puzzle.run.clues[i][0] = keep && next_rand(2) ? 0
            : count_seen(line, size, 0, 1);
        g_puzzle.run.clues[i][1] = keep && next_rand(2) ? 0
            : count_seen(line, size, size - 1, -1);
    }
}

/* Few failures, many in one line, or around the limit. */
static void add_failures(int size)
{
    int i, line, total;

    for (line = 0; line < 2 * size; line++)
        for (i = next_rand(4) ? next_rand(3) : next_rand(120); i > 0; i--)
        {
            total = g_puzzle.run.failures[line] + g_puzzle.tables.failure_weight;
            count_failure(&g_puzzle, line);
            assert(g_puzzle.run.failures[line]
                == (total < FAILURE_LIMIT * SCORE_UNIT ? total : total / 2));
        }
    for (line = 0; line < 2 * size; line++)
        assert(g_puzzle.run.failure_scores[line / size][line % size]
            == g_puzzle.run.failures[line] / SCORE_UNIT);
}

int main(void)
{
    int size, run, cell, digit;

    for (size = 2; size <= MAX_SIZE; size++)
        for (run = 0; run < (size == MAX_SIZE ? 1000 : 200); run++)
        {
            if (!init_puzzle(&g_puzzle, size, 1))
                return 2;
            if (run == 0)
                check_priors(size);
            g_puzzle.tables.failure_weight = (run % 3) * 2 * SCORE_UNIT / 3;
            set_clues(size);
            g_puzzle.config.prepared_size = 0;
            init_root_domain(&g_puzzle);
            add_failures(size);
            if (!place_singles(&g_puzzle)
                || !g_puzzle.run.cur_node->unfilled_lines)
            {
                free_solution_storage(&g_puzzle);
                continue;
            }
            check(size);
            while (g_puzzle.run.cur_node->unfilled_lines)
            {
                cell = next_rand(size * size);
                digit = next_rand(size);
                if (!has_candidate(&g_puzzle, DIGIT,
                        candidate_of(size, cell, digit)))
                    continue;
                remove_digits(&g_puzzle, cell, 1 << digit);
                if (!place_singles(&g_puzzle))
                    break;
                g_puzzle.run.cur_node->open_clues &= ~(1ull << (next_rand(2 * size)
                        + next_rand(2) * CLUE_SHIFT));
                if (g_puzzle.run.cur_node->unfilled_lines)
                    check(size);
            }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
