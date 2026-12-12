/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_storage_owned.h                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SOLUTION_STORAGE_OWNED_H
# define SOLUTION_STORAGE_OWNED_H
# include "puzzle_structs.h"

/*
** CLI (and C test harness) path that allocates solution storage with malloc
** for limits above one. The library itself only binds caller-owned storage
** (bind_solution_storage in solution_storage.h).
*/
int		init_puzzle(t_solver_state *puzzle, int size, t_sol_count max_sols);
int		init_solution_storage(t_solver_state *puzzle, t_sol_count max_sols);
void	free_solution_storage(t_solver_state *puzzle);

#endif
