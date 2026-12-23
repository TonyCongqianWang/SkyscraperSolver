/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/08 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "line_support.h"
#include "line_interval.h"
#include "line_table.h"
#include "bit_ops.h"

/* A line without clues only carries the all-different rule; leave it. */
static int	load_line(t_line_support *ls, const t_u16 *positions,
				int size, const int *clues)
{
	int	candidates;
	int	h;

	work_dp_init(ls->work, size);
	ls->size = size;
	candidates = 0;
	h = 0;
	while (++h <= size)
	{
		ls->pos_of[h] = positions[h - 1] & ((1 << size) - 1);
		candidates += bit_count(ls->pos_of[h]);
	}
	ls->has_clue = (clues[0] != 0 || clues[1] != 0);
	ls->impossible = (clues[0] > size || clues[1] > size
			|| clues[0] + clues[1] > size + 1);
	return (candidates);
}

void	line_support_setup(t_line_support *ls, const t_u16 *positions,
			int size, const int *clues)
{
	load_line(ls, positions, size, clues);
	if (ls->has_clue && !ls->impossible)
		line_support_setup_counts(ls, clues);
}

/*
** Returns 0 when no permutation of the line satisfies its rules. Lines with
** more than exact_max candidates get the interval relaxation: it may keep
** candidates that the exact support drops, and may miss an infeasible line.
*/
int	line_support_solve(t_line_support *ls, const t_u16 *positions,
		int size, const int *clues)
{
	int	candidates;

	ls->size = size;
	if (is_line_tabulated(ls, clues))
		return (line_table_solve(ls, positions, clues));
	candidates = load_line(ls, positions, size, clues);
	if (ls->has_clue && !ls->impossible)
	{
		if (ls->exact_max > 0 && size > 1 && candidates > ls->exact_max)
			return (line_interval_solve(ls, clues));
		line_support_setup_counts(ls, clues);
	}
	if (!line_support_forward(ls))
		return (0);
	line_support_backward(ls);
	return (1);
}
