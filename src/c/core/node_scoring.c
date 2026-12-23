/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_scoring.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "bit_ops.h"

/*
** A transition scores by the candidates left in its cell, by the places left
** for its value in its row and column, and by the entropy of both lines
** (selection_lut.c). The scores of all line digits are computed once per
** selection, so a transition costs two additions.
*/
void	score_lines(const t_node_state *node, t_line_scores *lines)
{
	const t_selection_lut	*lut;
	int						entropy;
	int						line;
	int						i;

	lut = &node->solver->tables.selection_lut;
	line = -1;
	while (++line < 2 * node->size)
	{
		entropy = (int)(lut->entropy_scale * node->domain.digit_entropy[line]);
		i = -1;
		while (++i < node->size)
			lines->scores[line][i] = (t_s16)(lut->line_scores[bit_count(
						node->domain.constrs.positions[line][i])] - entropy);
		while (i < SCORE_BLOCK)
			lines->scores[line][i++] = 0;
	}
}

/*
** The best sum of both line scores over the values of the mask. The compiler
** turns the loop into a few 16-bit vector operations.
*/
static int	best_sum(const t_s16 *restrict col, const t_s16 *restrict row,
				t_s16 values)
{
	static const t_s16	bits[SCORE_BLOCK] = {1, 2, 4, 8, 16, 32, 64, 128};
	t_s16				keep;
	t_s16				sum;
	t_s16				best;
	int					i;

	best = LOWEST_SCORE;
	i = -1;
	while (++i < SCORE_BLOCK)
	{
		sum = (t_s16)(col[i] + row[i]);
		keep = (t_s16)-((values & bits[i]) != 0);
		sum = (t_s16)((sum & keep) | (LOWEST_SCORE & ~keep));
		if (sum > best)
			best = sum;
	}
	return (best);
}

/* The score of the cell's best transition. */
int	score_cell(const t_node_state *node, const t_line_scores *lines, int cell)
{
	const t_s16	*col;
	const t_s16	*row;
	int			mask;
	int			best;
	int			last;

	mask = node->domain.valid_val_bmps[cell];
	col = lines->scores[cell % node->size];
	row = lines->scores[node->size + cell / node->size];
	best = best_sum(col, row, (t_s16)mask);
	if (mask >> SCORE_BLOCK)
	{
		last = col[SCORE_BLOCK] + row[SCORE_BLOCK];
		if (last > best)
			best = last;
	}
	return (node->solver->tables.selection_lut.cell_scores[bit_count(mask)]
		+ best);
}

/* The highest value of the cell among its best transitions. */
int	best_value(const t_node_state *node, const t_line_scores *lines, int cell)
{
	const t_s16	*col;
	const t_s16	*row;
	int			mask;
	int			idx;
	int			best;

	mask = node->domain.valid_val_bmps[cell];
	col = lines->scores[cell % node->size];
	row = lines->scores[node->size + cell / node->size];
	best = highest_bit_idx(mask);
	while (mask)
	{
		idx = highest_bit_idx(mask);
		mask ^= 1 << idx;
		if (col[idx] + row[idx] > col[best] + row[best])
			best = idx;
	}
	return (best + 1);
}
