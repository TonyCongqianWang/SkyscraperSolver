/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   restarts.h                                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef RESTARTS_H
# define RESTARTS_H
# include "puzzle_structs.h"
# include "search_steps.h"

/*
** An early guess that proves wrong late can make a search very large. While no
** solution is known, an attempt that does not get far is given up, and the
** search starts again at the root with what it has learned:
**
** - the lines keep their failures, so it guesses differently;
** - a lookahead at the root removes candidates before the first guess
**   (lookahead.h);
** - the first choices that were searched stay removed;
** - what the other guesses of the given up path have ruled out is used where the
**   search meets them again (kept_path.h).
**
** An attempt has got far if the search has come back to a low depth, as all
** guesses below are then settled. An attempt may take restart_nodes guesses,
** and twice as many for each of the lowest restart_levels levels it has come
** back to. Each attempt may take twice as many as the last.
*/
void	init_restarts(t_solver_state *puzzle);
/* Back to the root, where the lookahead begins. An attempt starts after it. */
void	restart(t_solver_state *puzzle);
void	start_attempt(t_solver_state *puzzle);

/* Most searches end while the first test still holds. */
static inline __attribute__((always_inline)) int
	is_restart_due(const t_solver_state *puzzle)
{
	t_node_count	nodes;
	int				level;

	nodes = puzzle->run.nodes_visited - puzzle->run.attempt_start;
	if (nodes < puzzle->run.attempt_nodes || puzzle->run.solutions_found)
		return (0);
	level = get_depth(puzzle);
	if (level > puzzle->run.returned_to)
		level = puzzle->run.returned_to;
	return (nodes >= puzzle->run.attempt_nodes
		<< (puzzle->tables.restart_levels - level));
}

#endif
