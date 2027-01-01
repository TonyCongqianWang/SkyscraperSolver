/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prior_tables.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include "bit_ops.h"
#include <string.h>

/* 255 * 2^((k - LOG_LIMIT) / 4): the number for each logarithm. */
#define LOG_LIMIT 37

static const t_u8	g_powers[LOG_LIMIT + 1] = {
	0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 3, 3,
	4, 5, 6, 7, 8, 9, 11, 13, 16, 19, 23, 27, 32,
	38, 45, 54, 64, 76, 90, 107, 128, 152, 180, 214, 255};

/*
** 4 * log2 of a number of units of 2^-20, rounded, plus 24. The factor of
** 2^(1/8) turns rounding down into rounding. The remainder, a number from 1 to
** 2 in units of 2^-16, is compared with 2^(1/4), 2^(1/2) and 2^(3/4).
*/
static int	scale_likelihood(t_u64 number)
{
	int	exponent;
	int	rest;
	int	scaled;

	number = number * 71468 >> 16;
	exponent = highest_bit(number);
	rest = (number << 16) >> exponent;
	scaled = 4 * (exponent - 20) + (rest >= 77936) + (rest >= 92682)
		+ (rest >= 110218) + 24;
	if (scaled < 0)
		return (0);
	if (scaled > LOG_LIMIT)
		return (LOG_LIMIT);
	return (scaled);
}

/*
** The part of the permutations, times size, so that it is 1 if a clue tells
** nothing. 1049 units are 0.001, as the clue checks keep digits that no
** permutation has.
*/
static void	set_priors(t_line_priors *priors, t_u32 (*ways)[MAX_SIZE],
						int size)
{
	t_u32	count;
	int		i;
	int		scaled;

	count = count_ways(ways);
	i = -1;
	while (count && ++i < MAX_SIZE * MAX_SIZE)
	{
		scaled = scale_likelihood((((t_u64)ways[i / MAX_SIZE][i % MAX_SIZE]
						* size) << 20) / count + 1049);
		priors->at[PRIOR_LOG][i / MAX_SIZE][i % MAX_SIZE] = scaled;
		priors->at[PRIOR_LINEAR][i / MAX_SIZE][i % MAX_SIZE]
			= g_powers[scaled];
	}
}

void	init_priors(t_size_tables *tables, int size)
{
	t_ways	ways;
	int		pair;

	init_line_ways(&ways, size);
	memset(tables->priors, 0, sizeof(tables->priors));
	pair = -1;
	while (++pair < CLUE_PAIRS)
		set_priors(&tables->priors[pair],
			ways.at[pair / (MAX_SIZE + 1)][pair % (MAX_SIZE + 1)], size);
}
