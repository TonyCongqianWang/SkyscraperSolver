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
#include "kept_path.h"
#include "lookahead.h"
#include "node_selection.h"
#include "propagation.h"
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

/* The next guess. Without one, the lookahead has changed the root. */
static inline int
	choose(t_solver_state *puzzle, t_candidate *choice)
{
	if (!puzzle->run.is_probing)
	{
		*choice = timed_select_choice(puzzle);
		return (1);
	}
	if (choose_probe(puzzle, choice))
		return (1);
	if (!puzzle->run.is_probing)
		start_attempt(puzzle);
	return (0);
}

/* What a propagated node comes to; returns if it is still open. */
static inline int
	settle_node(t_solver_state *puzzle, int is_open)
{
	t_candidate	choice;

	if (!is_open && puzzle->run.is_new_child)
	{
		choice = puzzle->run.choices[get_depth(puzzle) - 1];
		count_failure(puzzle, choice.at[COLUMN]);
		count_failure(puzzle, puzzle->run.size + choice.at[ROW]);
	}
	if (!is_open)
		return (0);
	if (puzzle->run.is_probing && get_depth(puzzle) > 0)
		leave_probe(puzzle);
	else if (!puzzle->run.is_probing && !puzzle->run.cur_node->unfilled_lines)
	{
		store_solution(puzzle);
		return (0);
	}
	return (1);
}

/*
** Changes the current node or moves to another one; 0 if the search is over. The
** way back takes no guess, so the limits are only checked before the next one.
** What ends without one is complete.
*/
static inline int
	take_step(t_solver_state *puzzle, int is_open)
{
	t_candidate	choice;

	if (!settle_node(puzzle, is_open))
		return (!solution_limit_reached(puzzle)
			&& !puzzle->run.is_out_of_memory && go_up(puzzle));
	if (search_timeout_check(&puzzle->timeout, puzzle->run.nodes_visited,
			&puzzle->stop))
		return (0);
	if (!puzzle->run.is_probing && is_restart_due(puzzle))
		restart(puzzle);
	if (choose(puzzle, &choice))
		go_down(puzzle, choice);
	return (1);
}

/*
** All kinds of steps end in the same propagation: guesses, probes, the way back
** and what was learned before. Keep this hot loop together and separate from
** setup even with link-time optimization.
*/
void	__attribute__((noinline))	tree_search(t_solver_state *puzzle)
{
	int	is_open;
	int	is_changed;

	is_changed = 1;
	while (is_changed)
	{
		is_open = propagate(puzzle);
		if (!is_open || !use_kept_path(puzzle))
			is_changed = take_step(puzzle, is_open);
	}
}
