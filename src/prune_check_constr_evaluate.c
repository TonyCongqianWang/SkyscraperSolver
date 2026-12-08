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

static int	get_cell_domain(t_node_state *state, int cell_idx, int size)
{
	if (state->domain.vals[cell_idx] != 0)
		return (1 << (state->domain.vals[cell_idx] - 1));
	return (state->domain.valid_val_bmps[cell_idx] & ((1 << size) - 1));
}

int	collect_domains(t_node_state *state, int *grid_indices,
		int size, int *cell_domains)
{
	int	i;
	int	mask;

	i = 0;
	while (i < size)
	{
		mask = get_cell_domain(state, grid_indices[i], size);
		if (mask == 0)
		{
			state->domain.is_invalid = 1;
			return (0);
		}
		cell_domains[i] = mask;
		i++;
	}
	return (1);
}

/*
** Removes every candidate of an unassigned cell that the line support
** left out, in one batch. Returns whether anything was removed.
*/
int	prune_unsupported(t_node_state *state, const t_line_support *ls,
		const int *cells)
{
	t_grid_update	updates[MAX_SIZE * MAX_SIZE];
	int				count;
	int				i;
	int				lost;

	count = 0;
	i = -1;
	while (++i < ls->size)
	{
		if (state->domain.vals[cells[i]] != 0)
			continue ;
		work_add(WORK_DP_PRUNE_VALUE_SCAN, ls->size);
		lost = ls->dom[i] & ~ls->support[i];
		while (lost)
		{
			updates[count].cell_idx = cells[i];
			updates[count++].val = lowest_bit_idx(lost) + 1;
			lost &= lost - 1;
		}
	}
	if (count > 0)
		update_domains(state, GRID_REMOVE, updates, count);
	return (count > 0);
}
