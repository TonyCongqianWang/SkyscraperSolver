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

/*
** An early guess that proves wrong late can make a search very large. While no
** solution is known, an attempt with too many dead ends is given up, and the
** search starts again at the root with what it has learned:
**
** - the lines keep their failures, so it guesses differently;
** - a lookahead at the root removes candidates before the first guess
**   (lookahead.h);
** - the first choices that were searched stay removed;
** - what the other guesses of the given up path have ruled out is used where the
**   search meets them again (kept_path.h).
**
** A dead end is a guess that leads to a contradiction at once. The first attempt
** may have restart_dead_ends of them, each further one RESTART_GROWTH times as
** many as the last. The probes of the lookahead do not count.
**
** After as many dead ends as the first attempt may have, the puzzle is hard and
** the guesses follow another rule (node_selection.h), also if a solution is
** known and the search does not start again.
*/
# define RESTART_GROWTH 4

void	init_restarts(t_solver_state *puzzle);
/* Back to the root, where the lookahead begins. */
void	restart(t_solver_state *puzzle);

static inline int
	is_restart_due(const t_solver_state *puzzle)
{
	return (puzzle->run.dead_ends >= puzzle->run.attempt_end
		&& !puzzle->run.solutions_found);
}

static inline int
	is_hard(const t_solver_state *puzzle)
{
	return (puzzle->run.dead_ends >= puzzle->tables.restart_dead_ends);
}

#endif
