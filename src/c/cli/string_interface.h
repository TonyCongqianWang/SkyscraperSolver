/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   string_interface.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:39 by towang            #+#    #+#             */
/*   Updated: 2025/01/28 20:22:14 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef STRING_INTERFACE_H
# define STRING_INTERFACE_H
# include "puzzle_structs.h"

/* Reads the value of -s; no value (NULL) means one solution. */
int		parse_max_solution(char *str, t_sol_count *result);
/*
** Returns 1, 0 if the clues are wrong, or -1 if the storage for max_solutions
** solutions cannot be allocated.
*/
int		init_puzzle_from_constr_str(t_solver_state *puzzle, char *str,
			t_sol_count max_solutions);
int		set_puzzle_grid_to_str_vals(t_solver_state *puzzle, char *str);

#endif
