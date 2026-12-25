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
#include "candidates.h"
#include "placement.h"
#include "node_selection.h"
#include "propagation.h"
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

/* A child of the current node in which the choice is placed. */
static int	enter_child(t_solver_state *puzzle, t_candidate choice)
{
	puzzle->run.nodes_visited++;
	puzzle->run.cur_node[1] = puzzle->run.cur_node[0];
	puzzle->run.cur_node++;
	place_candidate(puzzle, choice);
	if (propagate(puzzle))
		return (1);
	count_failure(puzzle, choice.at[COLUMN]);
	count_failure(puzzle, puzzle->run.size + choice.at[ROW]);
	return (0);
}

/* Back to the parent, whose choice has been searched and is removed. */
static int	leave_child(t_solver_state *puzzle, t_candidate choice)
{
	puzzle->run.cur_node--;
	remove_candidate(puzzle, choice, VIEW_COUNT);
	return (propagate(puzzle));
}

/*
** The next choice and its depth. An early guess that proves wrong late can make
** a search very large. So while no solution is known, the search starts again
** at the root when it reaches 1, 2, 4, ... times the limit. The lines keep their
** failures, so it then guesses differently. The first choices that were
** searched stay removed at the root.
*/
static int	choose(t_solver_state *puzzle, int depth)
{
	if (puzzle->run.nodes_visited >= puzzle->run.restart_nodes
		&& !puzzle->run.solutions_found)
	{
		puzzle->run.restart_nodes *= 2;
		puzzle->run.cur_node = puzzle->run.nodes;
		depth = 0;
	}
	puzzle->run.choices[depth] = timed_select_choice(puzzle);
	return (depth);
}

void	tree_search(t_solver_state *puzzle)
{
	int	depth;
	int	is_open;

	depth = 0;
	is_open = 1;
	while (!search_timeout_check(&puzzle->timeout, puzzle->run.nodes_visited,
			&puzzle->stop))
	{
		if (is_open && !puzzle->run.cur_node->unfilled_lines)
		{
			store_solution(puzzle);
			if (solution_limit_reached(puzzle))
				return ;
			is_open = 0;
		}
		if (is_open)
		{
			depth = choose(puzzle, depth);
			is_open = enter_child(puzzle, puzzle->run.choices[depth++]);
		}
		else if (depth-- == 0)
			return ;
		else
			is_open = leave_child(puzzle, puzzle->run.choices[depth]);
	}
}
