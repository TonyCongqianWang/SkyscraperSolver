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

/* Stop only in the outermost search. */
static int	stop_search_run(t_solver_state *puzzle, int start_d,
		t_search_frame *frame)
{
	if (start_d == 0 && !solution_limit_reached(puzzle)
		&& search_timeout_check(&puzzle->timeout,
			puzzle->run.main_nodes_visited, &puzzle->stop))
	{
		frame->node_sols.exhausted = 0;
		frame->node_sols.solutions_registered = puzzle->run.solutions_found;
		return (1);
	}
	return (0);
}

/*
** Searches below the current node, within its limits, and returns at it. The
** node may lie below the root of an enclosing search.
*/
t_sol_info	tree_search(t_solver_state *puzzle)
{
	t_search_frame	frames[MAX_STACK_DEPTH];
	int				d;
	int				start_d;

	puzzle->run.nodes_visited++;
	puzzle->run.main_nodes_visited++;
	if (has_reached_terminal_state(puzzle->run.cur_node))
		return (handle_leaf_node(puzzle));
	start_d = puzzle->run.node_stack_top;
	d = start_d;
	init_sol_info(&frames[d].node_sols, 1, 0);
	frames[d].registered_start = puzzle->run.solutions_found;
	init_node_transition(&frames[d].next);
	while (1)
	{
		if (stop_search_run(puzzle, start_d, &frames[start_d]))
			break ;
		if (process_search_frame(puzzle, &d, start_d, frames)
			== SEARCH_TERMINATE)
			break ;
	}
	return (frames[start_d].node_sols);
}
