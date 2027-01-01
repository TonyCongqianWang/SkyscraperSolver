/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   spot_tables.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include "spots.h"
#include <string.h>

/* The word of a node that has a spot of a view, and the spot's bit in there. */
static int	get_word(int view, int y, int x)
{
	return (view + get_part(y, x) * (BORDER - view));
}

static t_u64	make_spot(int view, int y, int x)
{
	if (y == MAX_SIZE - 1)
		return (1ULL << (BORDER_BITS * view + x));
	if (x == MAX_SIZE - 1)
		return (1ULL << (BORDER_BITS * view + BORDER_SIDE + y));
	return (1ULL << (8 * y + x));
}

/* Without the spots that are not placed any more and the rest of the cross. */
static void	init_kept(t_size_tables *tables, int size, int view, int spot)
{
	t_u64	*kept;
	int		y;
	int		x;
	int		i;

	y = spot / size;
	x = spot % size;
	kept = tables->kept_layers[view][y][x];
	i = -1;
	while (++i < size)
	{
		if (i != x)
			kept[get_word(view, y, i)] &= ~make_spot(view, y, i);
		if (i != y)
			kept[get_word(view, i, x)] &= ~make_spot(view, i, x);
	}
	tables->kept_spots[view][y][x][get_word(view, y, x)]
		&= ~make_spot(view, y, x);
}

void	init_spots(t_size_tables *tables, int size)
{
	int	i;
	int	view;
	int	y;
	int	x;

	memset(tables->spots, 0, sizeof(tables->spots));
	memset(tables->all_spots, 0, sizeof(tables->all_spots));
	memset(tables->kept_layers, 255, sizeof(tables->kept_layers));
	memset(tables->kept_spots, 255, sizeof(tables->kept_spots));
	i = -1;
	while (++i < VIEW_COUNT * size * size)
	{
		view = i / (size * size);
		y = i / size % size;
		x = i % size;
		tables->spots[get_part(y, x)][y][x] = make_spot(0, y, x);
		tables->all_spots[get_word(view, y, x)] |= make_spot(view, y, x);
		init_kept(tables, size, view, i % (size * size));
	}
}
