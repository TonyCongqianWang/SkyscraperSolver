/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_steps.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_STEPS_H
# define SEARCH_STEPS_H
# include "puzzle_structs.h"
# include "candidates.h"
# include "kept_path.h"
# include "node_selection.h"
# include "placement.h"
# include "propagation.h"

/* The guesses above the current node. */
static inline int	get_depth(const t_solver_state *puzzle)
{
	return (puzzle->run.cur_node - puzzle->run.nodes);
}

/* There is no kept path before the first restart. */
static inline __attribute__((always_inline)) int
	propagate_node(t_solver_state *puzzle)
{
	return (propagate(puzzle)
		&& (!puzzle->run.kept_length || apply_kept_path(puzzle)));
}

/*
** Down to a child of the current node in which the choice is placed, and back
** up to the parent, from which the choice is removed. Both propagate; 0 on a
** contradiction, which leaves the search in the same node.
*/
static inline __attribute__((always_inline)) int
	enter_child(t_solver_state *puzzle, t_candidate choice)
{
	puzzle->run.nodes_visited++;
	puzzle->run.choices[get_depth(puzzle)] = choice;
	puzzle->run.cur_node[1] = puzzle->run.cur_node[0];
	puzzle->run.cur_node++;
	place_candidate(puzzle, choice);
	if (propagate_node(puzzle))
		return (1);
	count_failure(puzzle, choice.at[COLUMN]);
	count_failure(puzzle, puzzle->run.size + choice.at[ROW]);
	return (0);
}

static inline __attribute__((always_inline)) int
	leave_child(t_solver_state *puzzle)
{
	int	depth;

	puzzle->run.cur_node--;
	depth = get_depth(puzzle);
	if (depth < puzzle->run.returned_to)
		puzzle->run.returned_to = depth;
	remove_candidate(puzzle, puzzle->run.choices[depth], VIEW_COUNT);
	return (propagate_node(puzzle));
}

#endif
