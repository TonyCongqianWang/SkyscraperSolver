/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_eval.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/09 16:57:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 10:51:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_eval.h"
#include "grid_availability.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

/* Smallest admissible value of the cell that is at least next->cell_val. */
int	set_next_valid_val(t_solver_state *puzzle, t_node_transition *next)
{
	int	mask;
	int	from;

	mask = puzzle->run.cur_node->domain.valid_val_bmps[next->cell_idx]
		& ((1 << puzzle->run.size) - 1);
	from = next->cell_val;
	if (from > 1)
		mask &= ~((1 << (from - 1)) - 1);
	if (mask == 0)
		return (0);
	next->cell_val = lowest_bit_idx(mask) + 1;
	return (1);
}
