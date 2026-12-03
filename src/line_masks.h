/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_masks.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/03 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */
#ifndef LINE_MASKS_H
# define LINE_MASKS_H
# include "puzzle_structs.h"

/*
** Line-digit position masks: bit p of positions[line][val - 1] is set when
** val is still admissible at position p of the line. Columns use the cell
** row as position, rows use the cell column, matching grid_constr_map.
*/
int		line_cell_idx(int line, int pos, int size);
int		next_cyclic_pos(int mask, int start);
int		lowest_bit_idx(int mask);
int		remove_line_position(t_node_state *state, int line, int pos,
			int val);

#endif
