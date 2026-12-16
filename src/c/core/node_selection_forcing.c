/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_forcing.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <string.h>
#include "node_selection_forcing.h"
#include "fixed_cells.h"
#include "bit_ops.h"
#include "params_math.h"
#include "params_config.h"
#include "work_instrumentation.h"

static void	add_cell(t_node_state *node, t_forcing_counts *fc, int cell)
{
	int	bmp;
	int	pair;
	int	v;
	int	row;
	int	col;

	bmp = node->domain.valid_val_bmps[cell];
	pair = (bit_count(bmp) == 2 && !is_cell_fixed(node, cell));
	row = cell / node->size;
	col = node->size + cell % node->size;
	v = 0;
	while (++v <= node->size)
	{
		if (!(bmp & (1 << (v - 1))))
			continue ;
		fc->places[row][v]++;
		fc->places[col][v]++;
		fc->pairs[row][v] += pair;
		fc->pairs[col][v] += pair;
	}
}

/*
** Counts the places of every value per line once per rescore; returns 0,
** scanning nothing, when the term is off (weight 0).
*/
int	init_forcing_counts(t_node_state *node, t_forcing_counts *fc)
{
	int	cell;

	fc->weight = get_sel_forcing_weight(solver_params(node->solver),
			node->size);
	if (fc->weight == 0.0)
		return (0);
	memset(fc->places, 0, sizeof(fc->places));
	memset(fc->pairs, 0, sizeof(fc->pairs));
	cell = -1;
	while (++cell < node->size * node->size)
		add_cell(node, fc, cell);
	work_add(&node->solver->work, WORK_DOMAIN_SCAN,
		node->size * node->size);
	return (1);
}

/*
** Singles that assigning value to cell forces at once: naked ones in the
** two-candidate peers holding the value, and hidden ones of the cell's other
** values that have one other place left in its row or column. Weighted and
** normalized by the 2N lines of the cell.
*/
double	forcing_term(t_node_state *node, const t_forcing_counts *fc,
			int cell, int value)
{
	int	row;
	int	col;
	int	bmp;
	int	forced;
	int	u;

	row = cell / node->size;
	col = node->size + cell % node->size;
	bmp = node->domain.valid_val_bmps[cell];
	forced = fc->pairs[row][value] + fc->pairs[col][value];
	if (bit_count(bmp) == 2)
		forced -= 2;
	u = 0;
	while (++u <= node->size)
		if (u != value && (bmp & (1 << (u - 1))))
			forced += (fc->places[row][u] == 2) + (fc->places[col][u] == 2);
	work_add(&node->solver->work, WORK_DOMAIN_SCAN, 1);
	return (fc->weight * forced / (2.0 * node->size));
}
