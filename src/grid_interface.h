/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_interface.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_INTERFACE_H
# define GRID_INTERFACE_H

# include "puzzle_structs.h"

typedef enum e_grid_op
{
	GRID_ASSIGN,
	GRID_REMOVE
}	t_grid_op;

typedef struct s_grid_update
{
	int	cell_idx;
	int	val;
}				t_grid_update;

void	update_domains(t_node_state *node, t_grid_op op,
			const t_grid_update *updates, int count);
int		update_grid(t_solver_state *puzzle, t_grid_op op,
			const t_grid_update *updates, int count);
int		set_cell_val(t_solver_state *puzzle, int cell_idx, int val);
int		set_cell_invalid(t_solver_state *puzzle, int cell_idx, int val);

#endif
