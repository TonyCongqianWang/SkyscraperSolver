/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop_tie.c                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_drop.h"
#include "fixed_cells.h"
#include "grid_availability.h"

int	drop_entry_valid(t_node_state *node, t_node_transition *entry)
{
	return (!is_cell_fixed(node, entry->cell_idx)
		&& is_valid_value(node, entry->cell_idx, entry->cell_val));
}

/* Value term first (it outweighs the drop terms), then the drop terms. */
static double	tie_bonus(t_node_state *node, const t_drop_terms *dt,
				t_node_transition *entry)
{
	double	bonus;

	bonus = dt->w_value * entry->cell_val / node->size;
	if (dt->has_drop)
		bonus += drop_term(node, dt, entry->cell_idx, entry->cell_val);
	return (bonus);
}

/*
** With a tie window, only the entries within it of the best base score get
** a bonus, shifted so the smallest is 0: they stay above every other entry
** and only their order among themselves changes.
*/
void	add_tie_terms(t_node_state *node, t_node_order *cache,
			const t_drop_terms *dt, double best)
{
	double	bonus[MAX_TRANSITIONS];
	double	low;
	int		i;

	low = 1e300;
	i = -1;
	while (++i < cache->items.count)
	{
		bonus[i] = -1e300;
		if (drop_entry_valid(node, &cache->items.entries[i])
			&& cache->items.entries[i].score >= best - dt->window)
		{
			bonus[i] = tie_bonus(node, dt, &cache->items.entries[i]);
			low = fmin_score(low, bonus[i]);
		}
	}
	if (dt->same_value)
		permute_same_value_ties(node, cache, bonus);
	else
		while (--i >= 0)
			if (bonus[i] > -1e300)
				cache->items.entries[i].score += bonus[i] - low;
}
