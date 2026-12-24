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

static void	init_cross(t_size_tables *tables, int size, int y, int x)
{
	int	i;

	i = -1;
	while (++i < size)
	{
		if (i != x)
			tables->crosses[get_part(y, i)][y][x] |= tables->spots[y][i];
		if (i != y)
			tables->crosses[get_part(i, x)][y][x] |= tables->spots[i][x];
	}
}

void	init_spots(t_size_tables *tables, int size)
{
	int	spot;
	int	y;
	int	x;

	memset(tables->crosses, 0, sizeof(tables->crosses));
	memset(tables->squares, 0, sizeof(tables->squares));
	spot = -1;
	while (++spot < size * size)
	{
		y = spot / size;
		x = spot % size;
		if (y == MAX_SIZE - 1)
			tables->spots[y][x] = 1ULL << x;
		else if (x == MAX_SIZE - 1)
			tables->spots[y][x] = 1ULL << (SIDE_SHIFT + y);
		else
			tables->spots[y][x] = 1ULL << (8 * y + x);
		tables->squares[get_part(y, x)] |= tables->spots[y][x];
	}
	while (--spot >= 0)
		init_cross(tables, size, spot / size, spot % size);
}
