/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   selection_weights.c                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include "node_selection.h"
#include "params_config.h"
#include <limits.h>

/*
** The highest count of failures with which the scores stay in 16 bits: half
** the range for each of a cell's lines, less what a line of all candidates
** takes. Up to there a higher limit only helps the search.
*/
int	find_failure_limit(const t_size_tables *tables, int size)
{
	int	room;

	room = SHRT_MAX / 2 - tables->candidate_weight * size * size;
	if (tables->failure_weight * UCHAR_MAX <= room)
		return (UCHAR_MAX);
	return (room / tables->failure_weight);
}

void	init_selection_weights(t_solver_state *puzzle, int size)
{
	const t_solver_params	*params;

	params = solver_params(puzzle);
	puzzle->tables.candidate_weight = (int)(SCORE_UNIT
			* get_sel_candidate_weight(params, size) + 0.5);
	puzzle->tables.failure_weight = (int)(SCORE_UNIT
			* params->sel_failure_weight + 0.5);
	puzzle->tables.failure_limit = find_failure_limit(&puzzle->tables,
			size);
}
