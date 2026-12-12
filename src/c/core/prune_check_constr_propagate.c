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
#include "entropy.h"

void	copy_indices(t_solver_state *puzzle, int *grid, int size)
{
	int	i;

	work_micro_begin(&puzzle->work, WORK_INDEX_COPY_CALL);
	work_add(&puzzle->work, WORK_INDEX_COPY_CALL, 1);
	work_add(&puzzle->work, WORK_INDEX_COPY_PAIR, size);
	i = 0;
	while (i < size)
	{
		grid[i] = puzzle->run.constr_bounds.cur_c_pair.grid_indeces[i];
		i++;
	}
	work_micro_end(&puzzle->work, WORK_INDEX_COPY_CALL);
}

int	check_ratios(t_solver_state *puzzle, int constr_idx, int size,
		const t_constr_limits *limits)
{
	double	local_ratio;

	if (puzzle->run.cur_node->domain.remaining_entropy
		< limits->global_min_entropy)
		return (0);
	local_ratio = get_relative_constr_entropy(puzzle->run.cur_node, constr_idx,
			size);
	return (local_ratio >= limits->min_entropy
		&& local_ratio <= limits->max_entropy);
}
