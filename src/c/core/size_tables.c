/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   size_tables.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include "cell_distance.h"
#include "entropy.h"
#include "line_masks.h"
#include "line_table.h"
#include "node_selection.h"
#include "params_config.h"
#include "params_depth_arrays.h"
#include <string.h>

static void	init_line_cells(t_size_tables *tables, int size)
{
	int	line;
	int	pos;
	int	cell;

	line = -1;
	while (++line < 2 * size)
	{
		pos = -1;
		while (++pos < size)
		{
			cell = line_cell_idx(line, pos, size);
			tables->line_cells[line][pos] = cell;
			tables->cell_lines[cell][line / size] = line;
		}
	}
}

/*
** At most dist buildings are seen in front of a cell dist cells behind a
** clue, and behind the cell only the taller ones can be, so
** clue <= dist + 1 + size - value. A clue of 1 keeps the tallest building at
** its end.
*/
static int	clue_values(int size, int clue, int dist)
{
	int	highest;

	highest = size;
	if (clue == 1 && dist > 0)
		highest = size - 1;
	else if (clue > dist + 1)
		highest = size + 1 + dist - clue;
	return ((1 << highest) - 1);
}

static void	init_clue_values(t_size_tables *tables, int size)
{
	int	clue;
	int	dist;

	clue = -1;
	while (++clue <= size)
	{
		dist = -1;
		while (++dist < size)
			tables->clue_values[clue][dist]
				= (t_u16)clue_values(size, clue, dist);
	}
}

/* config.prepared_size is 0 after a change of the parameters. */
void	prepare_size_tables(t_solver_state *puzzle)
{
	t_line_support	*ls;
	int				size;

	solver_config_ensure(&puzzle->config);
	size = puzzle->run.size;
	if (puzzle->tables.size == size && puzzle->config.prepared_size == size)
		return ;
	ensure_depth_arrays(puzzle);
	puzzle->tables.size = size;
	init_line_cells(&puzzle->tables, size);
	init_clue_values(&puzzle->tables, size);
	init_cell_distance_order(puzzle, size);
	puzzle->tables.max_entropy = compute_max_entropy(solver_params(puzzle),
			size);
	init_entropy_deltas(puzzle, size);
	init_selection_lut(puzzle, size);
	ls = &puzzle->line_support;
	ls->exact_max = (int)(solver_params(puzzle)->cp_interval_min_width * size);
	memset(ls->fwd, 0, sizeof(ls->fwd));
	init_line_table(&ls->table, size);
}
