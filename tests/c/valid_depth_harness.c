#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "tree_search.h"
#include "search_context.h"
#include "search_result.h"
#include "solution_info.h"
#include "solution_storage.h"

static t_solver_state puzzle;

static void reset(int size, int limit, int depth)
{
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, size, limit));
    puzzle.run.cur_node->tree.depth = depth;
}

static void test_leaf_depths(void)
{
    t_sol_info result;

    reset(4, 0, 5);
    puzzle.run.cur_node->search_policy.limits.max_depth = 5;
    result = tree_search(&puzzle);
    assert(result.min_valid_depth == 5 && !result.exhausted);
    /* A node invalidated by pruning contributes its parent depth. */
    puzzle.run.cur_node->domain.is_invalid = 1;
    result = tree_search(&puzzle);
    assert(result.min_valid_depth == 4 && result.exhausted);
    free_solution_storage(&puzzle);

    reset(4, 0, 0);
    puzzle.run.cur_node->domain.is_invalid = 1;
    result = tree_search(&puzzle);
    assert(result.min_valid_depth == -1 && result.exhausted);
    free_solution_storage(&puzzle);

    reset(2, 1, 3);
    set_cell_val(&puzzle, 0, 1);
    assert(puzzle.run.cur_node->domain.is_complete);
    result = tree_search(&puzzle);
    assert(result.min_valid_depth == 3 && result.solutions_registered == 1);
    free_solution_storage(&puzzle);
}

static void test_child_budget_and_bounded_return(void)
{
    t_node_transition next;
    t_sol_info result;

    reset(4, 9, 2);
    memset(&next, 0, sizeof(next));
    next.cell_val = 1;
    enter_search_child(&puzzle, next, 2);
    assert(puzzle.run.cur_node->search_policy.limits.max_solutions == 7);
    leave_search_child(&puzzle);
    assert(puzzle.run.cur_node->search_policy.limits.max_solutions == 9);
    free_solution_storage(&puzzle);

    reset(4, 0, 3);
    puzzle.run.cur_node->search_policy.limits.max_depth = 4;
    result = tree_search(&puzzle);
    assert(result.min_valid_depth == 4);
    assert(!result.exhausted && result.solutions_registered == 0);
    assert(puzzle.run.cur_node->tree.depth == 3);
    free_solution_storage(&puzzle);
}

static void test_aggregation_and_loop_exit(void)
{
    t_sol_info aggregate;
    t_sol_info child;

    reset(4, 0, 2);
    init_sol_info(&aggregate, 1, 2);
    assert(aggregate.min_valid_depth == VALID_DEPTH_UNSET);
    init_sol_info(&child, 0, 0);
    child.min_valid_depth = 8;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == 8);
    child.min_valid_depth = 5;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == 5);
    child.min_valid_depth = 9;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == 5);
    child.min_valid_depth = VALID_DEPTH_UNSET;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == 5);
    assert(!aggregate.exhausted && aggregate.solutions_registered == 2);
    finish_candidate_search(&aggregate, puzzle.run.cur_node);
    assert(aggregate.min_valid_depth == 5);
    init_sol_info(&aggregate, 1, 0);
    finish_candidate_search(&aggregate, puzzle.run.cur_node);
    assert(aggregate.min_valid_depth == 2);
    child.min_valid_depth = 6;
    aggregate.min_valid_depth = 6;
    puzzle.run.cur_node->domain.is_invalid = 1;
    finish_candidate_search(&aggregate, puzzle.run.cur_node);
    assert(aggregate.min_valid_depth == 1 && aggregate.exhausted);
    /* An invalid root's -1 contribution is real, not an unset marker. */
    child.min_valid_depth = -1;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == -1);
    child.min_valid_depth = VALID_DEPTH_UNSET;
    update_sol_info(&child, &aggregate);
    assert(aggregate.min_valid_depth == -1);
    free_solution_storage(&puzzle);
}

static void test_pruning_collapse_before_return(void)
{
    t_search_frame frames[1];
    int depth = 0;

    reset(4, 1, 3);
    init_sol_info(&frames[0].node_sols, 0, 1);
    frames[0].node_sols.min_valid_depth = 8;
    puzzle.run.cur_node->domain.is_invalid = 1;
    assert(check_backtrack(&puzzle, &depth, 0, frames) == SEARCH_TERMINATE);
    assert(frames[0].node_sols.min_valid_depth == 2);
    assert(frames[0].node_sols.solutions_registered == 1);
    assert(!frames[0].node_sols.exhausted);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_pruning_collapse_before_return();
    test_leaf_depths();
    test_child_budget_and_bounded_return();
    test_aggregation_and_loop_exit();
    return (0);
}
