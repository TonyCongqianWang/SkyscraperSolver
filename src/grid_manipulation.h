/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_manipulation.h                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 20:46:14 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_MANIPULATION_H
# define GRID_MANIPULATION_H
# include "puzzle_structs.h"

void	assign_value(t_node_state *state, int cell_idx, int val);
void	remove_value(t_node_state *state, int cell_idx, int val);
void	set_grid_val_internal(t_node_state *state, int cell_idx, int val);
void	set_value_invalid_internal(t_node_state *state, int cell_idx, int val);

#endif
