/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "place_selection.h"
#include "restarts.h"

/*
** Every line is scored, and masked if it is not among the candidates: skipping
** some costs mispredicted jumps. Without shifts by the line, compilers can score
** several at once.
*/
static inline int
	choose_line(const t_solver_state *puzzle)
{
	t_u64	candidates;
	int		best;
	int		ranked;
	int		line;

	candidates = puzzle->run.cur_node->open_clues;
	candidates |= candidates >> CLUE_SHIFT;
	candidates &= puzzle->run.cur_node->unfilled_lines;
	if (!candidates)
		candidates = puzzle->run.cur_node->unfilled_lines;
	best = 0;
	line = -1;
	while (++line < MAX_LINE_COUNT)
	{
		ranked = (int)rank(score_line(puzzle, line), line)
			& -(int)(((t_u32)candidates & puzzle->tables.line_bits[line]) != 0);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

t_candidate	select_choice(const t_solver_state *puzzle)
{
	t_spots	unplaced;
	int		line;
	int		view;

	if (is_hard(puzzle))
		return (select_hard_choice(puzzle));
	line = choose_line(puzzle);
	view = line >= puzzle->run.size;
	unplaced = get_unplaced(puzzle->run.cur_node, !view);
	return (place_in_line(puzzle, line, highest_bit(get_column(unplaced,
					line - view * puzzle->run.size))));
}
