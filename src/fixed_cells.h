/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   fixed_cells.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/30 19:48:43 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:17:45 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef FIXED_CELLS_H
# define FIXED_CELLS_H
# include "puzzle_structs.h"

int		is_fixed_in(const t_u64 *fixed, int cell);
int		is_cell_fixed(const t_node_state *state, int cell);
void	mark_cell_fixed(t_node_state *state, int cell);
int		get_cell_value(const t_node_state *state, int cell);
void	clear_fixed_cells(t_node_state *state);

#endif
