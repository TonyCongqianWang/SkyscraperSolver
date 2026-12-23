/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   size_tables.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SIZE_TABLES_H
# define SIZE_TABLES_H
# include "puzzle_structs.h"

/* Rebuilds the tables when the size or the parameters changed. */
void	prepare_size_tables(t_solver_state *puzzle);

/* selection_weights.c */
int		find_failure_limit(const t_size_tables *tables, int size);
void	init_selection_weights(t_solver_state *puzzle, int size);

#endif
