/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_table_build.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_table.h"
#include <string.h>

/*
** Class sizes, from the lines one height shorter: the shortest height is
** seen from one side at either end of the line, and hidden in the gaps
** between. Descending order keeps the shorter lines' values until used.
*/
static void	extend_counts(t_line_table *table, int size)
{
	int	left;
	int	right;

	left = MAX_SIZE + 1;
	while (--left > 0)
	{
		right = MAX_SIZE + 1;
		while (--right > 0)
			table->classes[left][right].count
				= table->classes[left][right].count * (size - 2)
				+ table->classes[left - 1][right].count
				+ table->classes[left][right - 1].count;
	}
}

static void	count_lines(t_line_table *table)
{
	int	left;
	int	right;

	table->classes[1][1].count = 1;
	left = 1;
	while (++left <= table->size)
		extend_counts(table, left);
	left = 0;
	while (++left <= MAX_SIZE)
	{
		right = 0;
		while (++right <= MAX_SIZE)
		{
			table->classes[left][0].count += table->classes[left][right].count;
			table->classes[0][right].count += table->classes[left][right].count;
		}
	}
}

static void	store_line(t_line_table *table, t_line_class *cls,
				t_u64 placements)
{
	if (cls->words == 0)
		return ;
	table->pool[cls->placements + cls->next] = placements;
	cls->next = (cls->next + cls->stride) % cls->count;
}

/*
** Enumerates the permutations by inserting the heights tallest first: a
** height is seen from the side where it lands outside all taller ones, and
** moves the ones right of it by a position.
*/
static void	insert_heights(t_line_table *table, const t_partial_line *line)
{
	t_partial_line	next;
	t_u64			low;
	int				slot;

	if (line->placed == table->size)
	{
		store_line(table, &table->classes[line->seen[0]][line->seen[1]],
			line->placements);
		store_line(table, &table->classes[line->seen[0]][0], line->placements);
		store_line(table, &table->classes[0][line->seen[1]], line->placements);
		return ;
	}
	slot = -1;
	while (++slot <= line->placed)
	{
		low = (((t_u64)1 << slot) - 1) * table->first_positions;
		next.placements = (line->placements & low)
			| ((line->placements & ~low) << 1)
			| ((t_u64)1 << (slot + table->size
					* (table->size - 1 - line->placed)));
		next.placed = line->placed + 1;
		next.seen[0] = line->seen[0] + (slot == 0);
		next.seen[1] = line->seen[1] + (slot == line->placed);
		insert_heights(table, &next);
	}
}

void	init_line_table(t_line_table *table, int size)
{
	t_partial_line	none;
	int				i;

	if (table->size == size)
		return ;
	table->size = size;
	memset(table->classes, 0, sizeof(table->classes));
	if (size > LINE_TABLE_MAX_SIZE)
		return ;
	table->first_positions = 0;
	i = -1;
	while (++i < size)
		table->first_positions |= (t_u64)1 << (i * size);
	memset(&none, 0, sizeof(none));
	count_lines(table);
	place_line_classes(table);
	insert_heights(table, &none);
	i = 0;
	while (++i < (MAX_SIZE + 1) * (MAX_SIZE + 1))
		fill_class_rows(table,
			&table->classes[i / (MAX_SIZE + 1)][i % (MAX_SIZE + 1)]);
}
