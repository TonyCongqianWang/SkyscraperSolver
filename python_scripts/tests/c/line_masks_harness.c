/* Differential test of line-digit position mask propagation (#79).
 *
 * The reference below is the former scalar Latin propagation: every
 * assignment attempts all 3 * (N - 1) invalidations in cyclic scan order and
 * hidden singles are located by scanning the whole line. Random sequences of
 * assignments and removals, including conflicting ones, are applied to a
 * reference node and a candidate node; every observable domain field, the
 * dirty-constraint stack, change flags and last_set_idx must stay identical
 * after each operation, and the candidate's position masks must equal the
 * transposed cell domains for every line and digit.
 */
#include "puzzle_init.h"
#include "grid_manipulation.h"
#include "grid_availability.h"
#include "cell_bounds.h"
#include "entropy.h"
#include "push_dirty_constraints.h"
#include "solution_storage.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;
static t_node_state g_ref;
static t_node_state g_new;

static void ref_set_val(t_node_state *s, int cell, int val);
static void ref_set_invalid(t_node_state *s, int cell, int val);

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
        if (is_cell_empty(s, idx) && is_valid_value(s, idx, val))
            ref_set_val(s, idx, val);
    }
}

static void ref_decrement_constr(t_node_state *s, int cell, int val)
{
    t_constrs_state *c = &s->domain.constrs;
    int col, row, ncol, nrow;

    col = s->solver->grid_constr_map[cell][0];
    s->domain.remaining_entropy -= entropy_delta_constr(
        c->num_val_positions[col][val - 1], s->size);
    ncol = --(c->num_val_positions[col][val - 1]);
    row = s->solver->grid_constr_map[cell][1];
    s->domain.remaining_entropy -= entropy_delta_constr(
        c->num_val_positions[row][val - 1], s->size);
    nrow = --(c->num_val_positions[row][val - 1]);
    if (ncol == 0 || nrow == 0)
        s->domain.is_invalid = 1;
    if (ncol == 1 && !s->domain.is_invalid)
        ref_line_single(s, cell, val, 1);
    if (nrow == 1 && !s->domain.is_invalid)
        ref_line_single(s, cell, val, 0);
}

static void ref_decrement_cell(t_node_state *s, int cell)
{
    short lb, ub;
    int left;

    left = --(s->domain.num_cell_vals[cell]);
    if (left == 0)
        s->domain.is_invalid = 1;
    else if (left == 1 && is_cell_empty(s, cell) && !s->domain.is_invalid)
    {
        get_cell_bounds(s, cell, &lb, &ub);
        ref_set_val(s, cell, lb);
    }
}

static void ref_set_invalid(t_node_state *s, int cell, int val)
{
    if (s->domain.is_invalid)
        return;
    if (s->domain.vals[cell] == val)
        s->domain.is_invalid = 1;
    if (is_valid_value(s, cell, val))
    {
        s->domain.remaining_entropy -= entropy_delta_cell(
            s->domain.num_cell_vals[cell], s->size);
        s->domain.valid_val_bmps[cell] &= ~(1 << (val - 1));
        update_cell_bounds(s, cell);
        ref_decrement_cell(s, cell);
        ref_decrement_constr(s, cell, val);
        s->rows_invalid_since_prune |= (1 << (cell / s->size));
        s->cols_invalid_since_prune |= (1 << (cell % s->size));
    }
}

static void ref_set_val(t_node_state *s, int cell, int val)
{
    int counter, n;

    n = s->size;
    /* #79: inadmissible assignments are rejected up front (the former code
     * only noticed them if a line peer later took the same value). */
    if (s->domain.vals[cell] != 0 || !is_valid_value(s, cell, val))
    {
        s->domain.is_invalid = 1;
        return;
    }
    s->domain.vals[cell] = val;
    s->rows_changed_since_prune |= (1 << (cell / n));
    s->cols_changed_since_prune |= (1 << (cell % n));
    s->domain.num_unset--;
    s->last_set_idx = cell;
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

static void compare(int size, int step)
{
    const t_domain_state *a = &g_ref.domain;
    const t_domain_state *b = &g_new.domain;
    int line, d, p, cell, want;

    if (a->num_unset != b->num_unset || a->is_complete != b->is_complete
        || a->is_invalid != b->is_invalid
        || a->remaining_entropy != b->remaining_entropy)
        fail("scalars", size, step);
    if (memcmp(a->vals, b->vals, sizeof(a->vals))
        || memcmp(a->valid_val_bmps, b->valid_val_bmps,
                  sizeof(a->valid_val_bmps))
        || memcmp(a->cell_bounds, b->cell_bounds, sizeof(a->cell_bounds))
        || memcmp(a->num_cell_vals, b->num_cell_vals,
                  sizeof(a->num_cell_vals))
        || memcmp(a->constrs.num_val_positions, b->constrs.num_val_positions,
                  sizeof(a->constrs.num_val_positions)))
        fail("domains", size, step);
    if (g_ref.last_set_idx != g_new.last_set_idx
        || g_ref.rows_changed_since_prune != g_new.rows_changed_since_prune
        || g_ref.cols_changed_since_prune != g_new.cols_changed_since_prune
        || g_ref.rows_invalid_since_prune != g_new.rows_invalid_since_prune
        || g_ref.cols_invalid_since_prune != g_new.cols_invalid_since_prune
        || g_ref.dirty_constrs.count != g_new.dirty_constrs.count
        || g_ref.dirty_constrs.in_stack_bmp != g_new.dirty_constrs.in_stack_bmp
        || memcmp(g_ref.dirty_constrs.entries, g_new.dirty_constrs.entries,
                  (size_t)g_ref.dirty_constrs.count))
        fail("metadata", size, step);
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

static void run_sequence(int size, int ops)
{
    int step, cell, val, line;

    for (line = 0; line < 2 * size; line++)
    {
        g_puzzle.constraint_pairs[line].fwd_val = (int)(next_rand() % 2);
        g_puzzle.constraint_pairs[line].bwd_val = (int)(next_rand() % 2);
    }
    g_ref = g_puzzle.node_stack[0];
    g_new = g_puzzle.node_stack[0];
    compare(size, -1);
    for (step = 0; step < ops && !g_new.domain.is_invalid
         && !g_new.domain.is_complete; step++)
    {
        cell = (int)(next_rand() % (unsigned int)(size * size));
        val = (int)(next_rand() % (unsigned int)size) + 1;
        if (next_rand() % 3 == 0)
        {
            /* Includes assignments to filled cells and removed values. */
            ref_set_val(&g_ref, cell, val);
            set_grid_val_internal(&g_new, cell, val, 0);
        }
        else
        {
            ref_set_invalid(&g_ref, cell, val);
            set_value_invalid_internal(&g_new, cell, val);
        }
        compare(size, step);
    }
}

int main(void)
{
    int size, seq;
    unsigned long long total;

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
