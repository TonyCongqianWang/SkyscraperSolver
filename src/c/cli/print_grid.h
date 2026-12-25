/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_grid.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:39 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 21:09:43 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRINT_GRID_H
# define PRINT_GRID_H
# include "print_io.h"
# include "puzzle_structs.h"

void	print_solution_grid(t_write_text write_text,
			const t_solution *solution, int size, int append_nl);
/* A line per row, the digits that no solution has as dots. */
void	print_solution_domains(t_write_text write_text,
			const t_solver_state *puzzle);

#endif
