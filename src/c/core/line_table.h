/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_table.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_TABLE_H
# define LINE_TABLE_H
# include "puzzle_structs.h"

/*
** Exact line support by table lookup, for small lines. The permutations of
** a line are grouped into classes by their clue pair (0: no clue on that
** side). A class lists its permutations as placements, one bit per height
** and position, height h (from 1) at position p in bit (h - 1) * size + p,
** and has one row per such bit: the set of its permutations that use it.
** Dropping the rows of the removed candidates from the full set leaves the
** permutations the line still admits. A candidate has support when its row
** meets them.
**
** Classes of more than 64 * LINE_CLASS_WORDS permutations are not covered,
** nor are lines above LINE_TABLE_MAX_SIZE. The table belongs to the solver
** instance and is kept across puzzles of the same size.
*/

/* Matching permutations listed before the rows settle the rest. */
# define LINE_MATCH_SCAN 16

/* A placed subset of the tallest heights, in relative positions. */
typedef struct s_partial_line
{
	t_u64	placements;
	int		placed;
	int		seen[2];
}	t_partial_line;

typedef struct s_line_match
{
	const t_u64	*rows;
	int			words;
	t_u64		alive[LINE_CLASS_WORDS];
}	t_line_match;

void	init_line_table(t_line_table *table, int size);
int		is_line_tabulated(const t_line_support *ls, const int *clues);
int		line_table_solve(t_line_support *ls, const t_u16 *positions,
			const int *clues);

/* line_table_classes.c */
void	place_line_classes(t_line_table *table);
void	fill_class_rows(t_line_table *table, const t_line_class *cls);

/* line_table_match.c */
void	match_drop_row(t_work_state *work, t_line_match *restrict match,
			int bit);
t_u64	match_fixed(const t_line_support *ls, t_line_match *match);
t_u64	match_support(const t_line_match *match,
			const t_u64 *placements, t_u64 wanted);

#endif
