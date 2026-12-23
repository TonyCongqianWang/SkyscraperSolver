/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_table_classes.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_table.h"
#include "bit_ops.h"
#include <string.h>

/*
** The slots of consecutive permutations of a class, which are alike, lie
** about 0.618 of the class apart, modulo its size: that spreads them evenly,
** so the support covers the candidates after a few of them. A stride without
** a common divisor visits every slot once.
*/
static int	class_stride(int count)
{
	int	stride;
	int	a;
	int	b;
	int	rest;

	stride = count * 309 / 500;
	b = 0;
	while (b != 1)
	{
		a = count;
		b = ++stride;
		while (a % b != 0)
		{
			rest = a % b;
			a = b;
			b = rest;
		}
	}
	return (stride);
}

/* Gives the small enough classes their place in the pool. */
void	place_line_classes(t_line_table *table)
{
	t_line_class	*cls;
	int				used;
	int				need;
	int				i;

	used = 0;
	i = 0;
	while (++i < (MAX_SIZE + 1) * (MAX_SIZE + 1))
	{
		cls = &table->classes[i / (MAX_SIZE + 1)][i % (MAX_SIZE + 1)];
		cls->words = (cls->count + 127) / 128 * 2;
		need = cls->words * (64 + table->size * table->size + 1);
		if (cls->words > LINE_CLASS_WORDS || used + need > LINE_TABLE_POOL)
			cls->words = 0;
		if (cls->words == 0)
			continue ;
		cls->stride = class_stride(cls->count);
		cls->placements = used;
		cls->rows = used + 64 * cls->words;
		used += need;
	}
	memset(table->pool, 0, used * sizeof(table->pool[0]));
}

/* The rows of a class, the last one for its full set. */
void	fill_class_rows(t_line_table *table, const t_line_class *cls)
{
	t_u64	*rows;
	t_u64	left;
	int		slot;

	rows = table->pool + cls->rows;
	slot = -1;
	while (cls->words > 0 && ++slot < cls->count)
	{
		left = table->pool[cls->placements + slot];
		while (left)
		{
			rows[lowest_bit_u64(left) * cls->words + slot / 64]
				|= (t_u64)1 << (slot % 64);
			left &= left - 1;
		}
		rows[table->size * table->size * cls->words + slot / 64]
			|= (t_u64)1 << (slot % 64);
	}
}
