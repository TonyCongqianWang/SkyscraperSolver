/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidates.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CANDIDATES_H
# define CANDIDATES_H
# include "puzzle_structs.h"

/*
** The candidates of the current node, held twice: by cell and by line and
** digit. A cell or a line's digit left with one candidate is queued as a
** single; one left with none sets run.is_invalid.
*/
void	queue_single(t_solver_state *puzzle, int cell, int digit);
/* One side only: places of a line's digit, or digits of a cell. */
void	shrink_places(t_solver_state *puzzle, int line, int digit, int removed);
void	shrink_cell(t_solver_state *puzzle, int cell, int digits);
/* Places of a line's digit, which must be candidates, and their cells. */
void	remove_places(t_solver_state *puzzle, int line, int digit, int places);
/* Both sides; the digits must be candidates of the cell. */
void	remove_digits(t_solver_state *puzzle, int cell, int digits);
/* singles.c: places the queued singles and those this creates. */
int		place_singles(t_solver_state *puzzle);

#endif
