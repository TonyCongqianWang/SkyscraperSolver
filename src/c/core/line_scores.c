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

/* The part of the scores that the clues determine, from no failures on. */
void	init_line_scores(t_solver_state *puzzle)
{
	int	line;

	line = -1;
	while (++line < 2 * puzzle->run.size)
		puzzle->run.line_scores[line] = puzzle->tables.clue_weight
			* (2 * MAX_SIZE - puzzle->run.clues[line][0]
				- puzzle->run.clues[line][1]);
}

void	count_failure(t_solver_state *puzzle, int line)
{
	if (puzzle->run.line_scores[line] < LINE_SCORE_LIMIT / 2)
		puzzle->run.line_scores[line] += puzzle->tables.failure_weight;
}
