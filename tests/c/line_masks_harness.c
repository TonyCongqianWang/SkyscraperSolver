/* Differential test of worklist Latin propagation (#79, #80).
 *
 * The reference below is the former scalar recursive propagation (except
 * that assigning a cell its current value is a no-op, as in update_domains): every
 * assignment attempts all 3 * (N - 1) invalidations in cyclic scan order and
 * hidden singles are located by scanning the whole line. Random sequences of
 * assignments, single removals, removal batches and assignment batches,
 * including conflicting ones, are applied to a reference node and a
 * candidate node.
 *
 * The candidate removes candidates through its masks and places the singles
 * they create from a queue, so it visits them in a different order. The
 * singles closure does not depend on that order: after each operation both
 * nodes must agree on validity, and a valid candidate must match every
 * domain field, entropy and dirty line. The candidate's position masks must
 * equal the transposed cell domains for every line and digit.
 *
 * The reference also keeps the former stored cell bounds, updated by a scalar
 * scan after every removal, the former per-removal entropy arithmetic (#78)
 * and the former cached cell and line-digit counts (#80). The candidate
 * derives bounds and counts from its masks; they must
 * match the reference after every operation.
 */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "grid_manipulation.h"
#include "grid_interface.h"
#include "singles_queue.h"
#include "grid_availability.h"
#include "cell_bounds.h"
#include "bit_ops.h"
#include "entropy.h"
#include "params_config.h"
#include "push_dirty_constraints.h"
#include "solution_storage.h"
#include "fixed_cells.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;
static t_node_state g_ref;
static t_node_state g_new;
static char g_ref_bounds[MAX_CELL_COUNT];
/* The reference keeps explicit values; the solver only a fixed-cell mask. */
static char g_ref_vals[MAX_CELL_COUNT];
static char g_ref_cells[MAX_CELL_COUNT];
static char g_ref_lines[MAX_N_CONSTR_PAIRS][MAX_SIZE];

static void ref_set_val(t_node_state *s, int cell, int val);
static void ref_set_invalid(t_node_state *s, int cell, int val);

/* Former stored-bounds update: scalar scans from both ends. */
static void ref_update_bounds(t_node_state *s, int cell)
{
    char lb, ub;

    lb = 1;
    while (lb < s->size && !is_valid_value(s, cell, lb))
        lb++;
    ub = (char)s->size;
    while (ub > 1 && !is_valid_value(s, cell, ub))
        ub--;
    g_ref_bounds[cell] = (char)((lb & 0x0F) | ((ub & 0x0F) << 4));
}

static void ref_line_single(t_node_state *s, int cell, int val, int col)
{
    int counter, idx, n;

    n = s->size;
    for (counter = 1; counter < n; counter++)
    {
        if (col)
            idx = (cell + counter * n) % (n * n);
        else
            idx = (cell / n) * n + (cell + counter) % n;
        if (!is_cell_fixed(s, idx) && is_valid_value(s, idx, val))
            ref_set_val(s, idx, val);
    }
}

static void ref_decrement_constr(t_node_state *s, int cell, int val)
{
    int col, row, ncol, nrow;

    col = s->solver->tables.cell_lines[cell][0];
    s->domain.remaining_entropy -= entropy_delta_constr(solver_params(s->solver),
        g_ref_lines[col][val - 1], s->size);
    ncol = --(g_ref_lines[col][val - 1]);
    row = s->solver->tables.cell_lines[cell][1];
    s->domain.remaining_entropy -= entropy_delta_constr(solver_params(s->solver),
        g_ref_lines[row][val - 1], s->size);
    nrow = --(g_ref_lines[row][val - 1]);
    if (ncol == 0 || nrow == 0)
        s->domain.is_invalid = 1;
    if (ncol == 1 && !s->domain.is_invalid)
        ref_line_single(s, cell, val, 1);
    if (nrow == 1 && !s->domain.is_invalid)
        ref_line_single(s, cell, val, 0);
}

static void ref_decrement_cell(t_node_state *s, int cell)
{
    int left;

    left = --(g_ref_cells[cell]);
    if (left == 0)
        s->domain.is_invalid = 1;
    else if (left == 1 && !is_cell_fixed(s, cell) && !s->domain.is_invalid)
    {
        ref_set_val(s, cell, g_ref_bounds[cell] & 0x0F);
    }
}

static void ref_set_invalid(t_node_state *s, int cell, int val)
{
    if (s->domain.is_invalid)
        return;
    if (g_ref_vals[cell] == val)
        s->domain.is_invalid = 1;
    if (is_valid_value(s, cell, val))
    {
        s->domain.remaining_entropy -= entropy_delta_cell(solver_params(s->solver),
            g_ref_cells[cell], s->size);
        s->domain.valid_val_bmps[cell] &= ~(1 << (val - 1));
        ref_update_bounds(s, cell);
        ref_decrement_cell(s, cell);
        ref_decrement_constr(s, cell, val);
    }
}

static void ref_set_val(t_node_state *s, int cell, int val)
{
    int counter, n;

    n = s->size;
    /* #79: inadmissible assignments are rejected up front (the former code
     * only noticed them if a line peer later took the same value). */
    if (g_ref_vals[cell] == val)
        return;
    if (g_ref_vals[cell] != 0 || !is_valid_value(s, cell, val))
    {
        s->domain.is_invalid = 1;
        return;
    }
    g_ref_vals[cell] = (char)val;
    mark_cell_fixed(s, cell);
    s->domain.num_unset--;
    for (counter = 0; counter < n - 1; counter++)
        ref_set_invalid(s, cell, ((val + counter) % n) + 1);
    for (counter = 1; counter < n; counter++)
        ref_set_invalid(s, (cell + counter * n) % (n * n), val);
    for (counter = 1; counter < n; counter++)
        ref_set_invalid(s, (cell / n) * n + (cell + counter) % n, val);
    if (s->domain.num_unset == 0)
        s->domain.is_complete = 1;
    if (!s->domain.is_invalid)
        push_dirty_constraints(s, cell);
}

static void fail(const char *what, int size, int step)
{
    fprintf(stderr, "line mask mismatch (%s) size=%d step=%d\n", what, size,
            step);
    exit(1);
}

static void compare_bounds(int size, int step)
{
    short lb, ub;
    int cell;

    g_puzzle.run.cur_node = &g_new;
    for (cell = 0; cell < size * size; cell++)
    {
        get_cell_bounds(&g_new, cell, &lb, &ub);
        if (lb != (g_ref_bounds[cell] & 0x0F)
            || ub != ((g_ref_bounds[cell] & 0xF0) >> 4))
            fail("bounds", size, step);
    }
    g_puzzle.run.cur_node = &g_puzzle.run.node_stack[0];
}

/* Entropy of a cell or line digit with count candidates left. */
static int cumulated_cell(const t_solver_params *p, int count, int size)
{
    int sum = 0;

    for (; count > 1; count--)
        sum += entropy_delta_cell(p, count, size);
    return sum;
}

static int cumulated_constr(const t_solver_params *p, int count, int size)
{
    int sum = 0;

    for (; count > 1; count--)
        sum += entropy_delta_constr(p, count, size);
    return sum;
}

static void compare_counts(int size, int step)
{
    int line, d, cell;

    for (cell = 0; cell < size * size; cell++)
    {
        if (bit_count(g_new.domain.valid_val_bmps[cell]) != g_ref_cells[cell]
            || get_cell_num_valids(&g_new, cell) != g_ref_cells[cell])
            fail("cell counts", size, step);
        for (d = 1; d <= size; d++)
            if (get_col_num_valids(&g_new, cell, d)
                    != g_ref_lines[g_puzzle.tables.cell_lines[cell][0]][d - 1]
                || get_row_num_valids(&g_new, cell, d)
                    != g_ref_lines[g_puzzle.tables.cell_lines[cell][1]][d - 1])
                fail("line counts", size, step);
    }
    for (line = 0; line < 2 * size; line++)
        for (d = 0; d < size; d++)
            if (bit_count(g_new.domain.constrs.positions[line][d])
                != g_ref_lines[line][d])
                fail("position counts", size, step);
}

/* The running line entropies equal the sums over the line's domains. */
static void compare_line_entropies(int size, int step)
{
    const t_solver_params *p = solver_params(&g_puzzle);
    int line, i, cells, digits;

    for (line = 0; line < 2 * size; line++)
    {
        cells = 0;
        digits = 0;
        for (i = 0; i < size; i++)
        {
            cells += cumulated_cell(p, g_ref_cells[
                g_puzzle.tables.line_cells[line][i]], size);
            digits += cumulated_constr(p, g_ref_lines[line][i], size);
        }
        if (g_new.domain.cell_entropy[line] != cells
            || g_new.domain.digit_entropy[line] != digits)
            fail("line entropies", size, step);
    }
}

static void compare(int size, int step)
{
    const t_domain_state *a = &g_ref.domain;
    const t_domain_state *b = &g_new.domain;
    int line, d, p, cell, want;

    if (a->is_invalid != b->is_invalid)
        fail("validity", size, step);
    if (b->is_invalid)
        return;
    if (a->num_unset != b->num_unset || a->is_complete != b->is_complete
        || a->remaining_entropy != b->remaining_entropy)
        fail("scalars", size, step);
    compare_line_entropies(size, step);
    for (cell = 0; cell < size * size; cell++)
        if (g_ref_vals[cell] != get_cell_value(&g_new, cell))
            fail("values", size, step);
    if (memcmp(a->fixed, b->fixed, sizeof(a->fixed))
        || memcmp(a->valid_val_bmps, b->valid_val_bmps,
                  sizeof(a->valid_val_bmps)))
        fail("domains", size, step);
    compare_counts(size, step);
    if (g_ref.dirty_lines != g_new.dirty_lines)
        fail("metadata", size, step);
    compare_bounds(size, step);
    for (line = 0; line < 2 * size; line++)
        for (d = 0; d < size; d++)
        {
            want = 0;
            for (p = 0; p < size; p++)
            {
                cell = line < size ? p * size + line
                                   : (line - size) * size + p;
                if (b->valid_val_bmps[cell] & (1 << d))
                    want |= 1 << p;
            }
            if (b->constrs.positions[line][d] != want)
                fail("positions", size, step);
        }
}

static unsigned int g_rng = 88172645u;

static unsigned int next_rand(void)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return g_rng;
}

/* One assignment or removal through the domain propagation entry point. */
static void apply_one(t_grid_op op, int cell, int val)
{
    t_grid_update update;

    update.cell_idx = cell;
    update.val = val;
    update_domains(&g_new, op, &update, 1);
}

/* A removal batch is propagated once at the end, the way line support
 * applies its prunes. */
static void run_batch(int size, int cell, int val)
{
    t_grid_update batch[8];
    int i, count;

    count = 2 + (int)(next_rand() % 5);
    for (i = 0; i < count; i++)
    {
        ref_set_invalid(&g_ref, cell, val);
        batch[i].cell_idx = cell;
        batch[i].val = val;
        cell = (int)(next_rand() % (unsigned int)(size * size));
        val = (int)(next_rand() % (unsigned int)size) + 1;
    }
    update_domains(&g_new, GRID_REMOVE, batch, count);
}

/* An assignment batch goes through update_domains, which leaves the
 * singles of each assignment pending until one drain at the end; the
 * reference propagates after every assignment. Both skip a cell that already
 * holds the value and reject one that holds another. */
static void run_assign_batch(int size, int cell, int val)
{
    t_grid_update updates[6];
    int i, count;

    count = 2 + (int)(next_rand() % 5);
    for (i = 0; i < count; i++)
    {
        updates[i].cell_idx = cell;
        updates[i].val = val;
        if (!g_ref.domain.is_invalid && g_ref_vals[cell] != val)
        {
            if (g_ref_vals[cell] != 0)
                g_ref.domain.is_invalid = 1;
            else
                ref_set_val(&g_ref, cell, val);
        }
        cell = (int)(next_rand() % (unsigned int)(size * size));
        val = (int)(next_rand() % (unsigned int)size) + 1;
    }
    update_domains(&g_new, GRID_ASSIGN, updates, count);
}

static void run_sequence(int size, int ops)
{
    int step, cell, val, line, kind;

    for (line = 0; line < 4 * size; line++)
        set_puzzle_clue(&g_puzzle, line, (int)(next_rand() % 2));
    g_ref = g_puzzle.run.node_stack[0];
    memset(g_ref_vals, 0, sizeof(g_ref_vals));
    g_new = g_puzzle.run.node_stack[0];
    for (cell = 0; cell < size * size; cell++)
    {
        ref_update_bounds(&g_ref, cell);
        g_ref_cells[cell] = (char)size;
    }
    for (line = 0; line < 2 * size; line++)
        for (val = 0; val < size; val++)
            g_ref_lines[line][val] = (char)size;
    compare(size, -1);
    for (step = 0; step < ops && !g_new.domain.is_invalid
         && !g_new.domain.is_complete; step++)
    {
        cell = (int)(next_rand() % (unsigned int)(size * size));
        val = (int)(next_rand() % (unsigned int)size) + 1;
        kind = (int)(next_rand() % 7);
        if (kind < 2)
        {
            /* Includes assignments to filled cells and removed values. */
            ref_set_val(&g_ref, cell, val);
            apply_one(GRID_ASSIGN, cell, val);
        }
        else if (kind < 5)
        {
            ref_set_invalid(&g_ref, cell, val);
            apply_one(GRID_REMOVE, cell, val);
        }
        else if (kind < 6)
            run_batch(size, cell, val);
        else
            run_assign_batch(size, cell, val);
        compare(size, step);
    }
}

static void check_bit_ops(void)
{
    int mask, bit, low, high, count;

    /* The tables cover MAX_SIZE bits; higher bits must be ignored. */
    if (MAX_SIZE > 9)
    {
        fprintf(stderr, "bit ops tables cover 9 bits only\n");
        exit(1);
    }
    for (mask = 0; mask < 0x10000; mask++)
    {
        low = -1;
        high = -1;
        count = 0;
        for (bit = 0; bit < 9; bit++)
            if (mask & (1 << bit))
            {
                if (low < 0)
                    low = bit;
                high = bit;
                count++;
            }
        if (lowest_bit_idx(mask) != low || highest_bit_idx(mask) != high
            || bit_count(mask) != count)
        {
            fprintf(stderr, "bit ops mismatch mask=%#x\n", mask);
            exit(1);
        }
    }
}

int main(void)
{
    int size, seq;
    unsigned long long total;

    check_bit_ops();
    total = 0;
    for (size = 1; size <= MAX_SIZE; size++)
    {
        if (!init_puzzle(&g_puzzle, size, 1))
            return 2;
        for (seq = 0; seq < 4000; seq++)
        {
            run_sequence(size, 3 * size * size);
            total++;
        }
        free_solution_storage(&g_puzzle);
    }
    printf("line mask differential sequences: %llu\n", total);
    return 0;
}
