/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_transition.c                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "search_context.h"
#include "solution_storage.h"
#include "grid_interface.h"
#include "node_selection_transition.h"
#include "strategy_routing.h"
#include "params_depth_arrays.h"

void	apply_search_transition(t_solver_state *puzzle, t_node_transition next,
			int is_neg)
{
	rollback_provisional_solution(puzzle);
	puzzle->run.cur_node->tree.depth++;
	if (puzzle->run.cur_node->tree.lookahead_depth == 0)
		puzzle->run.cur_node->tree.unbounded_depth
			= puzzle->run.cur_node->tree.depth;
	set_main_search_check_mode(puzzle->run.cur_node,
		effective_depth_bucket(puzzle));
	if (is_neg)
		set_cell_invalid(puzzle, next.cell_idx, next.cell_val);
	else
		set_cell_val(puzzle, next.cell_idx, next.cell_val);
}

void	enter_search_child(t_solver_state *puzzle, t_node_transition next,
			t_sol_count solutions_found)
{
	t_node_state	*node;
	int				d;

	d = ++puzzle->run.node_stack_top;
	work_add(&puzzle->work, WORK_NODE_COPY, 1);
	puzzle->run.node_stack[d] = puzzle->run.node_stack[d - 1];
	puzzle->run.cur_node = &puzzle->run.node_stack[d];
	node = puzzle->run.cur_node;
	if (node->search_policy.limits.max_solutions > 0)
		node->search_policy.limits.max_solutions -= solutions_found;
	apply_search_transition(puzzle, next, 0);
	puzzle->run.nodes_visited++;
	if (node->tree.lookahead_depth == 0)
		puzzle->run.main_nodes_visited++;
}

void	leave_search_child(t_solver_state *puzzle)
{
	puzzle->run.node_stack_top--;
	puzzle->run.cur_node = &puzzle->run.node_stack[puzzle->run.node_stack_top];
	sync_cache_stacks(puzzle);
}
