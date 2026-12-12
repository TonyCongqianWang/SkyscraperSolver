/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_text.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_text.h"

static int	clue_count(const char *str)
{
	int		space_expected;
	int		counter;

	counter = 0;
	space_expected = 0;
	while (*str)
	{
		if (space_expected && *str != ' ')
			return (0);
		else if (!space_expected && (*str < '0' || *str > '9'))
			return (0);
		else if (!space_expected)
			counter++;
		space_expected = !space_expected;
		str++;
	}
	if (!space_expected || counter % 4 != 0)
		return (0);
	if ((counter / 4) > MAX_SIZE || (counter / 4) < 1)
		return (0);
	return (counter / 4);
}

int	puzzle_text_clues(const char *str, char clues[4 * MAX_SIZE])
{
	int	size;
	int	i;

	size = clue_count(str);
	i = 0;
	while (i < 4 * size)
	{
		clues[i] = str[2 * i] - '0';
		if (clues[i] > size)
			return (0);
		i++;
	}
	return (size);
}

int	puzzle_text_grid(const char *str, int size, char *grid)
{
	int	idx;
	int	value;

	idx = 0;
	while (str[idx] && idx / 2 < size * size)
	{
		if (idx % 2 == 0)
		{
			value = str[idx] - '0';
			if (value < 0 || value > size)
				return (0);
			grid[idx / 2] = value;
		}
		else if (str[idx] != ' ')
			return (0);
		idx++;
	}
	return (!str[idx] && (idx + 1) == 2 * size * size);
}
