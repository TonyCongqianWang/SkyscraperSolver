/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_scores.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"

/* All of them, so that the scores fit a byte. Old failures fade this way. */
static void	halve_failures(t_solver_state *puzzle)
{
	int	line;

	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		puzzle->run.failures[line] /= 2;
		puzzle->run.failure_scores[line >= puzzle->run.size][
			line % puzzle->run.size] = puzzle->run.failures[line] / SCORE_UNIT;
	}
}

/* A check that found the line impossible, or a choice in it that failed. */
void	count_failure(t_solver_state *puzzle, int line)
{
	int	view;
	int	failures;

	view = line >= puzzle->run.size;
	failures = puzzle->run.failures[line] + puzzle->tables.failure_weight;
	puzzle->run.failures[line] = failures;
	puzzle->run.failure_scores[view][line - view * puzzle->run.size]
		= failures / SCORE_UNIT;
	if (failures >= FAILURE_LIMIT * SCORE_UNIT)
		halve_failures(puzzle);
}
