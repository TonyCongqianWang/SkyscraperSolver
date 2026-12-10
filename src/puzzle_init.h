/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_init.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/28 18:20:38 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PUZZLE_INIT_H
# define PUZZLE_INIT_H
# include "puzzle_structs.h"

void	set_puzzle_clue(t_solver_state *puzzle, int index, int value);
/* Release owned solution storage first. The stop flag is preserved. */
void	reset_instance_state(t_solver_state *puzzle);
/* No given cells until a grid argument is parsed. */
void	init_given_grid(t_solver_state *puzzle);
/* Bind solution storage and initialize the stop flag before first use. */
int		init_puzzle_bound(t_solver_state *puzzle, int size);
int		init_puzzle(t_solver_state *puzzle, int size, t_sol_count max_sols);

#endif
