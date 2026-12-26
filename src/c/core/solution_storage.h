/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_storage.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SOLUTION_STORAGE_H
# define SOLUTION_STORAGE_H
# include "puzzle_structs.h"
# include "layer_rows.h"
# include <stddef.h>

/*
** The caller's storage holds max_sols solutions, or the last one found when
** max_sols is 0 (no limit).
*/
size_t	solution_storage_size(t_sol_count max_sols);
int		bind_solution_storage(t_solver_state *puzzle, t_sol_count max_sols,
			t_solution *storage, size_t bytes);
int		solution_limit_reached(const t_solver_state *puzzle);
/*
** Stores the solved current node; the limit must not be reached. If there is no
** room for it, it is not counted and is_out_of_memory is set.
*/
void	store_solution(t_solver_state *puzzle);

/*
** Without a limit: the digits that a cell has in the solutions found, as a mask.
** After a complete search this is its smallest domain that keeps them all.
*/
static inline int
	get_solution_digits(const t_solver_state *puzzle, int row, int column)
{
	return (get_column(puzzle->run.solution_rows.spots[row], column));
}

#endif
