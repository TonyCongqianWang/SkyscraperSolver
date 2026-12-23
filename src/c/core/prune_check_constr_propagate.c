/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_propagate.c                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/26 13:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"
#include "pruning_schedule.h"

void	copy_indices(t_work_state *work, int *grid, const int *cells, int size)
{
	int	i;

	work_micro_begin(work, WORK_INDEX_COPY_CALL);
	work_add(work, WORK_INDEX_COPY_CALL, 1);
	work_add(work, WORK_INDEX_COPY_PAIR, size);
	i = 0;
	while (i < size)
	{
		grid[i] = cells[i];
		i++;
	}
	work_micro_end(work, WORK_INDEX_COPY_CALL);
}

int	check_ratios(t_solver_state *puzzle, int line,
		const t_constr_limits *limits)
{
	const t_node_state	*node;
	double				local_ratio;

	node = puzzle->run.cur_node;
	if (node->domain.remaining_entropy < limits->global_min_entropy)
		return (0);
	local_ratio = relative_line_entropy(node, line);
	return (local_ratio >= limits->min_entropy
		&& local_ratio <= limits->max_entropy);
}
