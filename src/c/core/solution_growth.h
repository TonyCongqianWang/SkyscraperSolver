/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_growth.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/26 01:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/26 01:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SOLUTION_GROWTH_H
# define SOLUTION_GROWTH_H
# include "puzzle_structs.h"

/*
** Raises the limit of a storage that is bound for fewer solutions. The search
** then makes room with resize, which gets the storage and its new size, so
** run.solutions may change. The caller frees the storage in the end.
*/
void	allow_solution_growth(t_solver_state *puzzle, t_sol_count max_sols,
			t_resize resize);
/*
** Makes room for eight times as many solutions, or for four or two times as many
** if there is not enough memory. Otherwise it returns 0 and sets
** is_out_of_memory, which ends the search. The solutions stored are kept.
*/
int		grow_solution_storage(t_solver_state *puzzle);

#endif
