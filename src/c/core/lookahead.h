/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   lookahead.h                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LOOKAHEAD_H
# define LOOKAHEAD_H
# include "puzzle_structs.h"

/*
** The search at the root that a restart begins with. It probes the digits of
** cells one by one: each is a guess, but the search goes no deeper than that.
** The root loses the digits that lead to a contradiction at once (failed
** literals) and the candidates that all other digits of the cell rule out.
**
** The first restart probes the cells with two digits, each later one those with
** up to two digits more.
*/
void	start_lookahead(t_solver_state *puzzle);
/*
** The next digit to probe at the root. 0 if there is none for now: the root is
** to be propagated, and the lookahead goes on if is_probing is still set.
*/
int		choose_probe(t_solver_state *puzzle, t_candidate *choice);
/* From a digit that is possible back to the root. */
void	leave_probe(t_solver_state *puzzle);

#endif
