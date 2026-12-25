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
# include "placement.h"

/* The guesses above the current node. */
static inline int	get_depth(const t_solver_state *puzzle)
{
	return (puzzle->run.cur_node - puzzle->run.nodes);
}

/* Makes a node above the current one the current one. */
static inline __attribute__((always_inline)) void
	return_to(t_solver_state *puzzle, int depth)
{
	puzzle->run.cur_node = puzzle->run.nodes + depth;
	puzzle->run.is_new_child = 0;
	puzzle->run.kept_used = 0;
}

/*
** Down to a new child of the current node in which the choice is placed, or
** back up to the parent, from which the choice is removed. The node is then to
** be propagated. 0 if there is no parent.
*/
static inline __attribute__((always_inline)) void
	go_down(t_solver_state *puzzle, t_candidate choice)
{
	puzzle->run.nodes_visited++;
	puzzle->run.choices[get_depth(puzzle)] = choice;
	puzzle->run.cur_node[1] = puzzle->run.cur_node[0];
	puzzle->run.cur_node++;
	puzzle->run.is_new_child = 1;
	place_candidate(puzzle, choice);
}

static inline __attribute__((always_inline)) int
	go_up(t_solver_state *puzzle)
{
	int	depth;

	depth = get_depth(puzzle) - 1;
	if (depth < 0)
		return (0);
	if (depth < puzzle->run.returned_to)
		puzzle->run.returned_to = depth;
	return_to(puzzle, depth);
	remove_candidate(puzzle, puzzle->run.choices[depth], VIEW_COUNT);
	return (1);
}

#endif
