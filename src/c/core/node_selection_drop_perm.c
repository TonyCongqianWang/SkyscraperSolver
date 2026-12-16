/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop_perm.c                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_drop.h"
#include "work_instrumentation.h"

/* Insertion sort of the slots by bonus, highest first, stable. */
static void	sort_slots(int *slot, int count, const double *bonus)
{
	int	i;
	int	j;
	int	key;

	i = 0;
	while (++i < count)
	{
		key = slot[i];
		j = i - 1;
		while (j >= 0 && bonus[slot[j]] < bonus[key])
		{
			slot[j + 1] = slot[j];
			j--;
		}
		slot[j + 1] = key;
	}
}

/*
** The tied entries of value v, in their current order, take the same slots
** again ordered by their bonus: only same-value ties move.
*/
static void	permute_value(t_node_order *cache, const double *bonus, int v)
{
	int					pos[MAX_CELL_COUNT];
	int					order[MAX_CELL_COUNT];
	t_node_transition	moved[MAX_CELL_COUNT];
	int					count;
	int					i;

	count = 0;
	i = -1;
	while (++i < cache->items.count && count < MAX_CELL_COUNT)
	{
		if (bonus[i] > -1e300 && cache->items.entries[i].cell_val == v)
		{
			pos[count] = i;
			order[count++] = i;
		}
	}
	sort_slots(order, count, bonus);
	i = -1;
	while (++i < count)
		moved[i] = cache->items.entries[order[i]];
	while (--i >= 0)
		cache->items.entries[pos[i]] = moved[i];
}

void	permute_same_value_ties(t_node_state *node, t_node_order *cache,
			const double *bonus)
{
	int	v;

	work_add(&node->solver->work, WORK_TRANSITION_SHIFT,
		cache->items.count);
	v = 0;
	while (++v <= node->size)
		permute_value(cache, bonus, v);
}

double	fmax_score(double a, double b)
{
	if (b > a)
		return (b);
	return (a);
}

double	fmin_score(double a, double b)
{
	if (b < a)
		return (b);
	return (a);
}
