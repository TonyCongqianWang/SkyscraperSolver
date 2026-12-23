/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_table.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_table.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

int	is_line_tabulated(const t_line_support *ls, const int *clues)
{
	return (ls->table.size == ls->size
		&& clues[0] <= ls->size && clues[1] <= ls->size
		&& ls->table.classes[clues[0]][clues[1]].words > 0);
}

static void	load_match(const t_line_support *ls, const t_line_class *cls,
				t_line_match *match)
{
	int	i;

	match->words = cls->words;
	match->rows = ls->table.pool + cls->rows;
	i = -1;
	while (++i < cls->words)
		match->alive[i] = match->rows[ls->size * ls->size * cls->words + i];
}

/* Loads the line; returns its placements, 0 if a height has none left. */
static t_u64	load_placements(t_line_support *ls, const t_u16 *positions)
{
	t_u64	placements;
	int		h;

	work_dp_init(ls->work, ls->size);
	placements = 0;
	h = 0;
	while (++h <= ls->size)
	{
		ls->pos_of[h] = positions[h - 1];
		if (ls->pos_of[h] == 0)
			return (0);
		placements |= (t_u64)ls->pos_of[h] << ((h - 1) * ls->size);
	}
	return (placements);
}

/* The exact support in supp; 0 when no permutation is left. */
int	line_table_solve(t_line_support *ls, const t_u16 *positions,
		const int *clues)
{
	const t_line_class	*cls;
	t_line_match		match;
	t_u64				support;
	t_u64				missing;
	int					h;

	support = load_placements(ls, positions);
	if (support == 0)
		return (0);
	cls = &ls->table.classes[clues[0]][clues[1]];
	load_match(ls, cls, &match);
	missing = match_fixed(ls, &match);
	while (missing)
	{
		match_drop_row(ls->work, &match, lowest_bit_u64(missing));
		missing &= missing - 1;
	}
	support = match_support(&match, ls->table.pool + cls->placements, support);
	h = ls->size + 1;
	while (--h > 0)
		ls->supp[h] = (support >> ((h - 1) * ls->size))
			& ((1 << ls->size) - 1);
	return (support != 0);
}
