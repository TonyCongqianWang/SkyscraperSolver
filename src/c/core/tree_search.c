/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   tree_search.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "tree_search.h"
#include "search_timeout.h"
#include "node_selection_transition.h"
#include "solution_info.h"
#include "solution_storage.h"
#include <stddef.h>

static int	enter_search_run(t_solver_state *puzzle, t_lookahead_pass pass)
{
	if (puzzle->run.cur_node->search_policy.mode == SEARCH_LOOKAHEAD)
	{
		puzzle->run.cur_node->lookahead_ctx->probe_pass = pass;
		return (0);
	}
	puzzle->run.nodes_visited++;
	if (puzzle->run.cur_node->tree.lookahead_depth == 0)
		puzzle->run.main_nodes_visited++;
	return (has_reached_terminal_state(puzzle->run.cur_node));
}

/* Stop only in the outer DFS, after nested probes return. */
static int	stop_search_run(t_solver_state *puzzle, int start_d,
		t_search_frame *frame, const t_lookahead_config *config)
{
	if (!config && start_d == 0
		&& puzzle->run.cur_node->tree.lookahead_depth == 0
		&& !solution_limit_reached(puzzle)
		&& search_timeout_check(&puzzle->timeout,
			puzzle->run.main_nodes_visited, &puzzle->stop))
	{
		frame->node_sols.exhausted = 0;
		frame->node_sols.solutions_registered = puzzle->run.solutions_found;
		return (1);
	}
	return (0);
}

t_sol_info	run_tree_search(t_solver_state *puzzle,
			const t_lookahead_config *config, t_lookahead_pass pass)
{
	t_search_frame	frames[MAX_STACK_DEPTH];
	int				d;
	int				start_d;

	rollback_provisional_solution(puzzle);
	if (enter_search_run(puzzle, pass))
		return (handle_leaf_node(puzzle));
	start_d = puzzle->run.node_stack_top;
	d = start_d;
	init_sol_info(&frames[d].node_sols, 1, 0);
	frames[d].registered_start = puzzle->run.solutions_found;
	init_node_transition(&frames[d].next);
	frames[d].probe_config = config;
	frames[d].probe_pass = pass;
	while (1)
	{
		if (stop_search_run(puzzle, start_d, &frames[start_d], config))
			break ;
		if (process_search_frame(puzzle, &d, start_d, frames)
			== SEARCH_TERMINATE)
			break ;
	}
	return (frames[start_d].node_sols);
}

t_sol_info	tree_search(t_solver_state *puzzle)
{
	return (run_tree_search(puzzle, NULL, LOOKAHEAD_NONE));
}
