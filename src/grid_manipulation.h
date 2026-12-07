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

/*
** assign_value and remove_value queue the singles they create on the solver,
** not on the node, and do not drain them. A batch of these calls on one node
** may share a single drain, but the caller must run drain_singles on that
** node before any grid operation outside the batch and before cur_node
** changes. Otherwise stale singles reach another node and the queue may
** overflow. The _internal wrappers drain on their own.
*/
void	assign_value(t_node_state *state, int cell_idx, int val);
void	remove_value(t_node_state *state, int cell_idx, int val);
void	set_grid_val_internal(t_node_state *state, int cell_idx, int val);
void	set_value_invalid_internal(t_node_state *state, int cell_idx, int val);

#endif
