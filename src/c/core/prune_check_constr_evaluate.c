/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_evaluate.c                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/21 19:15:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"
#include "grid_availability.h"
#include "grid_interface.h"
#include "bit_ops.h"

/* Positions that lost some height: the union of pos_of[h] & ~supp[h]. */
static int	lost_positions(const t_line_support *ls)
{
	int	h;
	int	lost;

	work_add(ls->work, WORK_DP_PRUNE_VALUE_SCAN, ls->size);
	lost = 0;
	h = 0;
	while (++h <= ls->size)
		lost |= ls->pos_of[h] & ~ls->supp[h];
	return (lost);
}

/* Heights (bit h - 1) that position pos lost. */
static int	lost_heights(const t_line_support *ls, int pos)
{
	int	h;
	int	lost;

	work_add(ls->work, WORK_DP_PRUNE_VALUE_SCAN, ls->size);
	lost = 0;
	h = 0;
	while (++h <= ls->size)
		if (((ls->pos_of[h] & ~ls->supp[h]) >> pos) & 1)
			lost |= 1 << (h - 1);
	return (lost);
}

/*
** Removes every candidate the line support left out, in one batch, in
** position order and then height order. An assigned cell keeps its value,
** which is always supported. Returns whether anything was removed.
*/
int	prune_unsupported(t_node_state *state, const t_line_support *ls,
		const int *cells)
{
	t_grid_update	updates[MAX_SIZE * MAX_SIZE];
	int				count;
	int				positions;
	int				pos;
	int				lost;

	count = 0;
	positions = lost_positions(ls);
	while (positions)
	{
		pos = lowest_bit_idx(positions);
		positions &= positions - 1;
		lost = lost_heights(ls, pos);
		while (lost)
		{
			updates[count].cell_idx = cells[pos];
			updates[count++].val = lowest_bit_idx(lost) + 1;
			lost &= lost - 1;
		}
	}
	if (count > 0)
		update_domains(state, GRID_REMOVE, updates, count);
	return (count > 0);
}
