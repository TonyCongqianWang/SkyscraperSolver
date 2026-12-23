/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   tree_search_checks.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "tree_search.h"
#include "solution_info.h"
#include "solution_storage.h"

/* The solutions registered since the frame was entered. */
void	sync_frame_registrations(t_solver_state *puzzle, t_search_frame *frame)
{
	frame->node_sols.solutions_registered
		= puzzle->run.solutions_found - frame->registered_start;
}

static int	should_stop_frame(t_solver_state *puzzle, t_search_frame *frame)
{
	if (solution_limit_reached(puzzle))
		return (1);
	return (!frame->node_sols.exhausted
		|| check_sol_target(&frame->node_sols, puzzle->run.cur_node));
}

static t_search_result	stop_frame(t_solver_state *puzzle, int *d,
						int start_d, t_search_frame *frames)
{
	frames[*d].node_sols.exhausted = 0;
	return (check_backtrack(puzzle, d, start_d, frames));
}

t_search_result	check_search_frame(t_solver_state *puzzle, int *d,
					int start_d, t_search_frame *frames)
{
	t_sol_info	result;

	sync_frame_registrations(puzzle, &frames[*d]);
	if (should_stop_frame(puzzle, &frames[*d]))
		return (stop_frame(puzzle, d, start_d, frames));
	if (!has_reached_terminal_state(puzzle->run.cur_node))
		return (SEARCH_PROCEED_TO_BRANCH);
	result = handle_leaf_node(puzzle);
	update_sol_info(&result, &frames[*d].node_sols);
	return (check_backtrack(puzzle, d, start_d, frames));
}
