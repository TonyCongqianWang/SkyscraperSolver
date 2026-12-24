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
#include <string.h>

static t_u64	make_spot(int y, int x)
{
	if (y == MAX_SIZE - 1)
		return (1ULL << x);
	if (x == MAX_SIZE - 1)
		return (1ULL << (BORDER_SIDE + y));
	return (1ULL << (8 * y + x));
}

static void	init_cross(t_size_tables *tables, int size, int y, int x)
{
	int	i;

	i = -1;
	while (++i < size)
	{
		if (i != x)
			tables->crosses[get_part(y, i)][y][x] |= make_spot(y, i);
		if (i != y)
			tables->crosses[get_part(i, x)][y][x] |= make_spot(i, x);
	}
}

void	init_spots(t_size_tables *tables, int size)
{
	int	spot;
	int	y;
	int	x;
	int	view;

	memset(tables->spots, 0, sizeof(tables->spots));
	memset(tables->crosses, 0, sizeof(tables->crosses));
	memset(tables->all_spots, 0, sizeof(tables->all_spots));
	spot = -1;
	while (++spot < size * size)
	{
		y = spot / size;
		x = spot % size;
		tables->spots[get_part(y, x)][y][x] = make_spot(y, x);
		init_cross(tables, size, y, x);
		view = -1;
		while (++view < VIEW_COUNT)
		{
			tables->all_spots[view] |= tables->spots[0][y][x];
			tables->all_spots[BORDER]
				|= tables->spots[1][y][x] << BORDER_BITS * view;
		}
	}
}
