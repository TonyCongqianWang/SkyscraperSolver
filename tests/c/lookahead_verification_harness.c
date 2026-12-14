#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "grid_interface.h"
#include "search_context.h"
#include "solution_storage.h"
#include "prune_check_constr.h"
#include "pruning_configs.h"
#include "params_depth_arrays.h"
#include "tree_search.h"

static t_solver_state puzzle;
static int propagation_calls, constraint_calls;

int __real_check_line_clues(t_solver_state *solver, int line);
int __wrap_check_line_clues(t_solver_state *solver, int line)
{
    ++constraint_calls;
    return __real_check_line_clues(solver, line);
}

/* Observe optional analysis without letting it alter the test's branch path. */
int __wrap_process_constraint(t_solver_state *solver, int idx, int size,
                             const t_constr_limits *limits)
{
    (void)solver; (void)idx; (void)size; (void)limits;
    ++propagation_calls;
    return 0;
}

static t_node_transition next_value(int cell, int value)
{
    t_node_transition next;
    memset(&next, 0, sizeof(next));
    next.cell_idx = cell;
    next.cell_val = value;
    return next;
}

static t_probe_request reset(int depth)
{
    t_probe_request request;
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    puzzle.run.constraint_pairs[0].fwd_val = 4;
    request.next = next_value(0, 1);
    request.depth = depth;
    request.check_mode = g_check_constr;
    request.check_mode.run_prop = 1;
    propagation_calls = 0;
    constraint_calls = 0;
    return request;
}

static void assert_checked(int extra)
{
    assert(constraint_calls > 0);
    assert((propagation_calls > 0) == extra);
}

static void test_depth_boundary(void)
{
    t_probe_request request = reset(2);
    t_node_state saved;
    assert(enter_probe(&puzzle, &request, &saved));
    assert_checked(0);
    enter_search_child(&puzzle, next_value(4, 2), 0);
    assert(puzzle.run.cur_node->tree.depth == 2);
    assert_checked(1);
    leave_search_child(&puzzle);
    leave_probe(&puzzle, &saved);
    assert(memcmp(&saved, puzzle.run.cur_node, sizeof(saved)) == 0);
    free_solution_storage(&puzzle);
}

/*
** A depth-2 probe whose first assignment reaches its progress limit while
** still below its depth limit. Its own transition is the probe's depth 1
** and a child would already sit at the depth limit, so the progress limit
** has to be reached by the transition itself: cell 1 keeps only {1, 2},
** and assigning cell 0 = 1 places cell 1 = 2 as a Latin single. Two cells
** set from 16 meets the target 16 - 2 at depth 1 < 2.
*/
static void test_progress_boundary(void)
{
    t_probe_request request = reset(2);
    t_grid_update narrow[2] = {{1, 3}, {1, 4}};
    t_node_state saved;

    update_domains(puzzle.run.cur_node, GRID_REMOVE, narrow, 2);
    assert(puzzle.run.cur_node->domain.num_unset == 16);
    assert(enter_probe(&puzzle, &request, &saved));
    assert(puzzle.run.cur_node->tree.depth == 1);
    assert(puzzle.run.cur_node->tree.depth
        < puzzle.run.cur_node->search_policy.limits.max_depth);
    assert(puzzle.run.cur_node->search_policy.limits.target_nunset == 14);
    assert(puzzle.run.cur_node->domain.num_unset <= 14);
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_PROGRESS_LIMIT);
    assert_checked(1);
    leave_probe(&puzzle, &saved);
    assert(memcmp(&saved, puzzle.run.cur_node, sizeof(saved)) == 0);
    free_solution_storage(&puzzle);
}

static void test_nested_boundary(void)
{
    t_probe_request request = reset(2);
    t_node_state outer, inner;
    assert(enter_probe(&puzzle, &request, &outer));
    request.next = next_value(4, 2);
    request.depth = 1;
    assert(enter_probe(&puzzle, &request, &inner));
    assert(puzzle.run.cur_node->tree.lookahead_depth == 2);
    assert(puzzle.run.cur_node->tree.depth == puzzle.run.cur_node->search_policy.limits.max_depth);
    assert_checked(0);
    leave_probe(&puzzle, &inner);
    assert(memcmp(&inner, puzzle.run.cur_node, sizeof(inner)) == 0);
    /* Restoring the outer probe must also restore its leaf checking mode. */
    enter_search_child(&puzzle, next_value(4, 2), 0);
    assert_checked(1);
    leave_search_child(&puzzle);
    leave_probe(&puzzle, &outer);
    free_solution_storage(&puzzle);
}

static void test_depth_one_and_ordinary_checks(void)
{
    t_probe_request request = reset(1);
    t_node_state saved;
    assert(enter_probe(&puzzle, &request, &saved));
    assert_checked(1);
    leave_probe(&puzzle, &saved);
    free_solution_storage(&puzzle);
    /* The main search checks with the node's check mode: validity only at
     * the root, propagation once the node carries a propagating mode. */
    request = reset(2);
    set_cell_val(&puzzle, 0, 1);
    assert_checked(0);
    free_solution_storage(&puzzle);
    request = reset(2);
    puzzle.run.cur_node->search_policy.check = request.check_mode;
    set_cell_val(&puzzle, 0, 1);
    assert_checked(1);
    free_solution_storage(&puzzle);
}

static int same_check(t_check_mode a, t_check_mode b)
{
    return a.run_constr == b.run_constr && a.run_prop == b.run_prop
        && a.continue_min_entropy == b.continue_min_entropy
        && a.continue_slope == b.continue_slope
        && a.constr.min_entropy == b.constr.min_entropy
        && a.constr.max_entropy == b.constr.max_entropy
        && a.constr.global_min_entropy == b.constr.global_min_entropy;
}

/* Bucket a child of the current node enters with: its depth and the cells
 * assigned before its own transition. */
static int child_bucket(void)
{
    return (puzzle.run.cur_node->tree.depth + 1) * DEPTH_STRIDE
        + puzzle.run.squared_size - puzzle.run.cur_node->domain.num_unset;
}

/* A main-search child takes the main check mode of its bucket on entry; a
 * probe child keeps the lookahead check mode it was entered with. */
static void test_child_check_modes(void)
{
    t_probe_request request = reset(2);
    t_node_state saved;
    t_check_mode main_mode;
    int d;

    d = child_bucket();
    main_mode = main_check_mode(&puzzle, d);
    enter_search_child(&puzzle, next_value(4, 2), 0);
    assert(same_check(puzzle.run.cur_node->search_policy.check, main_mode));
    d = child_bucket();
    request.check_mode = lookahead_check_mode(&puzzle, d);
    assert(!same_check(request.check_mode, main_check_mode(&puzzle, d)));
    assert(enter_probe(&puzzle, &request, &saved));
    assert(same_check(puzzle.run.cur_node->search_policy.check, request.check_mode));
    enter_search_child(&puzzle, next_value(8, 3), 0);
    assert(same_check(puzzle.run.cur_node->search_policy.check, request.check_mode));
    leave_search_child(&puzzle);
    leave_probe(&puzzle, &saved);
    assert(same_check(puzzle.run.cur_node->search_policy.check, main_mode));
    leave_search_child(&puzzle);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_depth_boundary();
    test_progress_boundary();
    test_nested_boundary();
    test_depth_one_and_ordinary_checks();
    test_child_check_modes();
    return 0;
}
