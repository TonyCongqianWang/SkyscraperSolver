/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   tree_search.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "tree_search.h"
#include "node_selection.h"
#include "restarts.h"
#include "search_steps.h"
#include "search_timeout.h"
#include "solution_storage.h"

static t_candidate	timed_select_choice(t_solver_state *puzzle)
{
	t_candidate	choice;

	work_micro_begin(&puzzle->work, WORK_SELECTION_CALL);
	choice = select_choice(puzzle);
	work_add(&puzzle->work, WORK_SELECTION_CALL, 1);
	work_add(&puzzle->work, WORK_SELECTION_CELL, puzzle->run.size);
	work_micro_end(&puzzle->work, WORK_SELECTION_CALL);
	return (choice);
}

/* Also stops at the solution limit. */
static int	is_search_over(t_solver_state *puzzle)
{
	return (solution_limit_reached(puzzle)
		|| search_timeout_check(&puzzle->timeout, puzzle->run.nodes_visited,
			&puzzle->stop));
}

void	tree_search(t_solver_state *puzzle)
{
	int	is_open;

	is_open = 1;
	while (!is_search_over(puzzle))
	{
		if (is_open && !puzzle->run.cur_node->unfilled_lines)
		{
			store_solution(puzzle);
			is_open = 0;
		}
		else if (is_open && is_restart_due(puzzle))
			is_open = restart(puzzle);
		else if (is_open)
			is_open = enter_child(puzzle, timed_select_choice(puzzle));
		else if (get_depth(puzzle) == 0)
			return ;
		else
			is_open = leave_child(puzzle);
	}
}
