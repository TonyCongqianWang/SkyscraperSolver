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
#include "bit_ops.h"
#include "line_support.h"
#include "node_selection.h"
#include "params_config.h"
#include <string.h>

static void	init_cells(t_size_tables *tables, int size)
{
	int	cell;
	int	col;
	int	row;

	cell = -1;
	while (++cell < size * size)
	{
		col = cell % size;
		row = cell / size;
		tables->cells[cell].lines[0] = col;
		tables->cells[cell].lines[1] = size + row;
		tables->cells[cell].places[0] = row;
		tables->cells[cell].places[1] = col;
		tables->cells[cell].line_bits = 1u << col | 1u << (size + row);
		tables->line_cells[col][row] = cell;
		tables->line_cells[size + row][col] = cell;
	}
}

/* The entries by set of digits or places, for sizes up to MAX_SIZE. */
static void	init_set_tables(t_size_tables *tables)
{
	int	set;
	int	count;
	int	i;

	set = -1;
	while (++set < DIGIT_SET_COUNT)
	{
		count = bit_count(set);
		tables->place_counts[set] = count;
		tables->place_squares[set] = count * count;
		i = -1;
		while (++i < RATED_CELLS)
		{
			tables->place_gaps[set][i] = 255;
			if (count > 1 && set >> i & 1)
				tables->place_gaps[set][i] = 0;
		}
		tables->digit_states[set] = 0;
		i = -1;
		while (++i < 8)
			if (set >> i & 1)
				tables->digit_states[set] |= 0xffULL << 8 * i;
	}
}

/*
** Runs line support on column 0 of an empty grid with every pair of clues.
** The column's clues are zero before and after.
*/
static void	init_clue_digits(t_solver_state *puzzle, int size)
{
	t_line_support	line;
	t_u8			*clues;
	int				pair;
	int				i;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	clues = puzzle->run.clues[0];
	i = -1;
	while (++i < size)
		puzzle->run.cur_node->cells[i * size] = (1 << size) - 1;
	puzzle->run.cur_node->places[0][size - 1] = (1 << size) - 1;
	pair = -1;
	while (++pair < (size + 1) * (size + 1))
	{
		clues[0] = pair / (size + 1);
		clues[1] = pair % (size + 1);
		if (!find_line_support(puzzle, 0, &line))
			memset(line.support, 0, sizeof(line.support));
		i = -1;
		while (++i < size)
			puzzle->tables.clue_digits[clues[0]][clues[1]][i]
				= line.support[i];
	}
	memset(clues, 0, 2);
}

/* config.prepared_size is 0 after a change of the parameters. */
void	prepare_size_tables(t_solver_state *puzzle)
{
	int	size;

	solver_config_ensure(&puzzle->config);
	size = puzzle->run.size;
	if (puzzle->tables.size == size && puzzle->config.prepared_size == size)
		return ;
	puzzle->config.prepared_size = size;
	puzzle->tables.size = size;
	init_cells(&puzzle->tables, size);
	init_set_tables(&puzzle->tables);
	init_clue_digits(puzzle, size);
	puzzle->tables.candidate_weight = (int)(SCORE_UNIT
			* get_sel_candidate_weight(solver_params(puzzle), size) + 0.5);
}
