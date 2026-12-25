/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   kept_path.h                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef KEPT_PATH_H
# define KEPT_PATH_H
# include "puzzle_structs.h"

/*
** What a restart keeps of the path it gives up: its guesses and the nodes below
** them. A candidate that is gone there cannot hold together with the guesses
** down to that node, which makes the path a set of nogoods. As soon as the
** search has the first guesses of the path placed again, in any order and
** guessed or not, the current node loses the candidates that they rule out.
**
** This only holds while no solution is known: a solution that was found is
** gone from the nodes as well.
*/
void	keep_path(t_solver_state *puzzle);
/*
** Removes what the next guess of the path rules out if it is placed. The node
** is then to be propagated. 0 if there is no such guess.
*/
int		use_kept_path(t_solver_state *puzzle);

#endif
