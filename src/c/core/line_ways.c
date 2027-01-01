/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_ways.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include <string.h>

/* All permutations counted for a pair of clues: each has digit 0 once. */
t_u32	count_ways(t_u32 places[MAX_SIZE][MAX_SIZE])
{
	t_u32	count;
	int		place;

	count = 0;
	place = -1;
	while (++place < MAX_SIZE)
		count += places[0][place];
	return (count);
}

/*
** From the permutations of size - 1 digits to those of size: all digits get one
** higher, and a new lowest digit is inserted. In front only the first clue sees
** it, at the end only the last, in between none. Here for the higher digits. In
** place, as what is read has lower indexes than what was written.
*/
static void	shift_digits(t_ways *ways, int size, int a, int b)
{
	t_u32	*shifted;
	int		digit;
	int		i;
	int		place;

	i = size * (size - 1);
	while (--i >= 0)
	{
		digit = i / size;
		place = i % size;
		shifted = &ways->at[a][b][digit + 1][place];
		*shifted = 0;
		if (place > 0)
			*shifted = ways->at[a - 1][b][digit][place - 1]
				+ (place - 1) * ways->at[a][b][digit][place - 1];
		if (place < size - 1)
			*shifted += ways->at[a][b - 1][digit][place]
				+ (size - 2 - place) * ways->at[a][b][digit][place];
	}
}

/* The new digit itself. */
static void	insert_lowest(t_ways *ways, int size, int a, int b)
{
	t_u32	count;
	int		place;

	count = count_ways(ways->at[a][b]);
	place = 0;
	while (++place < size - 1)
		ways->at[a][b][0][place] = count;
	ways->at[a][b][0][0] = count_ways(ways->at[a - 1][b]);
	ways->at[a][b][0][size - 1] = count_ways(ways->at[a][b - 1]);
}

/* A missing clue allows what any clue allows. */
static void	add_missing_clues(t_ways *ways, int a, int b)
{
	t_u32	count;
	int		i;

	i = -1;
	while (++i < MAX_SIZE * MAX_SIZE)
	{
		count = ways->at[a][b][i / MAX_SIZE][i % MAX_SIZE];
		ways->at[0][b][i / MAX_SIZE][i % MAX_SIZE] += count;
		ways->at[a][0][i / MAX_SIZE][i % MAX_SIZE] += count;
		ways->at[0][0][i / MAX_SIZE][i % MAX_SIZE] += count;
	}
}

/* Both clues together are at most size + 1. */
void	init_line_ways(t_ways *ways, int size)
{
	int	digits;
	int	pair;

	memset(ways, 0, sizeof(*ways));
	ways->at[1][1][0][0] = 1;
	digits = 1;
	while (++digits <= size)
	{
		pair = digits * digits;
		while (--pair >= 0)
		{
			if (pair / digits + pair % digits >= digits)
				continue ;
			shift_digits(ways, digits, pair / digits + 1, pair % digits + 1);
			insert_lowest(ways, digits, pair / digits + 1, pair % digits + 1);
		}
	}
	pair = size * size;
	while (--pair >= 0)
		add_missing_clues(ways, pair / size + 1, pair % size + 1);
}
