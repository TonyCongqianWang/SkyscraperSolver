/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_utils.c                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/21 19:15:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/21 19:15:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"
#include "grid_availability.h"
#include "grid_interface.h"

static int	get_cell_domain(t_node_state *state, int cell_idx, int size)
{
	int	domain_mask;
	int	v;

	domain_mask = 0;
	if (state->domain.vals[cell_idx] != 0)
		return (1 << (state->domain.vals[cell_idx] - 1));
	v = 1;
	while (v <= size)
	{
		work_add(WORK_DOMAIN_SCAN, 1);
		if (is_valid_value(state, cell_idx, v))
			domain_mask |= (1 << (v - 1));
		v++;
	}
	return (domain_mask);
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
** Candidates are still enumerated in ascending value order. A value v is
** supported when an incoming maximum m >= v keeps the clue reachable, or
** when one of the prefix intervals for m < v meets the record requirement.
*/
static void	collect_cell_prunes(t_prune_args *args, int i,
				t_grid_update *updates, int *count)
{
	int	v;
	int	cell;
	int	kept_max;
	int	prefix_union;

	cell = args->grid_indices[i];
	kept_max = dp_highest_kept_max(args, i);
	prefix_union = 0;
	v = 0;
	while (++v <= args->size)
	{
		work_add(WORK_DP_PRUNE_VALUE_SCAN, 1);
		prefix_union = dp_extend_prefix_union(args, i, v - 1, prefix_union);
		if (is_valid_value(args->state, cell, v) && v > kept_max
			&& !dp_record_supported(args, i, v, prefix_union))
		{
			updates[*count].cell_idx = cell;
			updates[*count].val = v;
			(*count)++;
		}
	}
}

int	prune_candidates(t_prune_args *args)
{
	t_grid_update	updates[MAX_SIZE * MAX_SIZE];
	int				count;
	int				i;
	int				cell;

	count = 0;
	i = 0;
	while (i < args->size)
	{
		cell = args->grid_indices[i];
		if (args->state->domain.vals[cell] == 0)
			collect_cell_prunes(args, i, updates, &count);
		i++;
	}
	if (count > 0)
	{
		set_cells_invalid_batch(args->solver, updates, count, g_check_none);
		return (1);
	}
	return (0);
}
