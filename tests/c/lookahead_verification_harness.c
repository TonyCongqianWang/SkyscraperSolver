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
#include "check_node_validity.h"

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
    propagation_calls = 0;
    constraint_calls = 0;
    return request;
}

/* A check mode that propagates every line it checks. */
static t_check_mode propagating(void)
{
    t_check_mode mode = g_check_constr;
    mode.run_prop = 1;
    return mode;
}

static void assert_checked(int extra)
{
    assert(constraint_calls > 0);
    assert((propagation_calls > 0) == extra);
}

/* Probes only check clues, also at their depth limit. */
static void test_depth_boundary(void)
{
    t_probe_request request = reset(2);
    t_node_state saved;
    puzzle.run.cur_node->search_policy.check = propagating();
    assert(enter_probe(&puzzle, &request, &saved));
    assert_checked(0);
    enter_search_child(&puzzle, next_value(4, 2), 0);
    assert(puzzle.run.cur_node->tree.depth == 2);
    assert_checked(0);
    leave_search_child(&puzzle);
    leave_probe(&puzzle, &saved);
    assert(memcmp(&saved, puzzle.run.cur_node, sizeof(saved)) == 0);
    free_solution_storage(&puzzle);
}

/*
** A depth-2 probe whose first assignment reaches its progress limit while
** still below its depth limit: cell 1 keeps only {1, 2}, and assigning
** cell 0 = 1 places cell 1 = 2 as a Latin single. Two cells set from 16
** meets the target 16 - 2 at depth 1 < 2. The leaf only checks clues.
*/
static void test_progress_boundary(void)
{
    t_probe_request request = reset(2);
    t_grid_update narrow[2] = {{1, 3}, {1, 4}};
    t_node_state saved;

    update_domains(puzzle.run.cur_node, GRID_REMOVE, narrow, 2);
    assert(puzzle.run.cur_node->domain.num_unset == 16);
    puzzle.run.cur_node->search_policy.check = propagating();
    assert(enter_probe(&puzzle, &request, &saved));
    assert(puzzle.run.cur_node->tree.depth == 1);
    assert(puzzle.run.cur_node->search_policy.limits.target_nunset == 14);
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_PROGRESS_LIMIT);
    assert_checked(0);
    leave_probe(&puzzle, &saved);
    assert(memcmp(&saved, puzzle.run.cur_node, sizeof(saved)) == 0);
    free_solution_storage(&puzzle);
}

/* The main search checks with the node's check mode. */
static void test_main_search_checks(void)
{
    t_probe_request request = reset(2);

    (void)request;
    set_cell_val(&puzzle, 0, 1);
    assert_checked(0);
    free_solution_storage(&puzzle);
    request = reset(2);
    puzzle.run.cur_node->search_policy.check = propagating();
    set_cell_val(&puzzle, 0, 1);
    assert_checked(1);
    free_solution_storage(&puzzle);
}

static int same_check(t_check_mode a, t_check_mode b)
{
    return a.run_constr == b.run_constr && a.run_prop == b.run_prop
        && a.continue_min_entropy == b.continue_min_entropy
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

/* A main-search child takes the main check mode of its bucket on entry;
 * inside a probe every node checks clues only, and leaving the probe
 * restores the main mode. */
static void test_child_check_modes(void)
{
    t_probe_request request = reset(2);
    t_node_state saved;
    t_check_mode main_mode;
    t_check_mode mode;

    main_mode = main_check_mode(&puzzle, child_bucket());
    enter_search_child(&puzzle, next_value(4, 2), 0);
    assert(same_check(puzzle.run.cur_node->search_policy.check, main_mode));
    assert(enter_probe(&puzzle, &request, &saved));
    mode = select_search_check_mode(puzzle.run.cur_node);
    assert(same_check(mode, g_check_constr));
    leave_probe(&puzzle, &saved);
    mode = select_search_check_mode(puzzle.run.cur_node);
    assert(same_check(mode, main_mode));
    leave_search_child(&puzzle);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_depth_boundary();
    test_progress_boundary();
    test_main_search_checks();
    test_child_check_modes();
    return 0;
}
