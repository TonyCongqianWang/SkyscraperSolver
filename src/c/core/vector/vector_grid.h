/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   vector_grid.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VECTOR_GRID_H
# define VECTOR_GRID_H
# include "grid_bytes.h"
# include "layer_rows.h"
# include <string.h>

/* See vectors.h. All cells at once, from the highest bit on. */
static inline __attribute__((always_inline)) void
	join_digits(const t_spots *cells, t_u8 *grid)
{
	t_part	parts[GRID_PARTS];
	t_part	marks[GRID_PARTS];
	int		bit;
	int		i;

	memset(parts, 0, sizeof(parts));
	bit = DIGIT_BITS;
	while (--bit >= 0)
	{
		spread_marks((t_bytes)(t_longs){cells[bit].square, 0},
			spread_mask(get_row(cells[bit], MAX_SIZE - 1)),
			spread_mask(get_column(cells[bit], MAX_SIZE - 1)), marks);
		i = -1;
		while (++i < GRID_PARTS)
			parts[i] += parts[i] - marks[i];
	}
	i = -1;
	while (++i < GRID_PARTS)
		parts[i] += 1;
	memcpy(grid, parts, GRID_BYTES);
}

#endif
