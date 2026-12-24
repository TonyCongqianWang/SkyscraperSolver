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
#include "spots.h"
#include "line_support.h"
#include "node_selection.h"
#include "params_config.h"
#include <string.h>

static void	init_line_cells(t_size_tables *tables, int size)
{
	int	cell;

	cell = -1;
	while (++cell < size * size)
	{
		tables->line_cells[cell % size][cell / size] = cell;
		tables->line_cells[size + cell / size][cell % size] = cell;
	}
}

/* What the clues of column 0 leave of it when it is empty. */
static void	set_clue_digits(t_solver_state *puzzle, int size, t_u16 *digits)
{
	t_line_support	line;
	int				i;

	if (!find_line_support(puzzle, 0, &line))
		return ;
	i = -1;
	while (++i < size * size)
	{
		if (line.kept[get_part(i / size, i % size)]
			& puzzle->tables.spots[i / size][i % size])
			digits[i % size] |= 1 << i / size;
	}
}

/* For every pair of clues. The column's clues are zero before and after. */
static void	init_clue_digits(t_solver_state *puzzle, int size)
{
	t_u8	*clues;
	int		pair;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	clues = puzzle->run.clues[0];
	puzzle->run.cur_node->parts[0].layers[COLUMN][0]
		= puzzle->tables.squares[0];
	puzzle->run.cur_node->parts[1].layers[COLUMN][0]
		= puzzle->tables.squares[1];
	memset(puzzle->tables.clue_digits, 0, sizeof(puzzle->tables.clue_digits));
	pair = -1;
	while (++pair < (size + 1) * (size + 1))
	{
		clues[0] = pair / (size + 1);
		clues[1] = pair % (size + 1);
		set_clue_digits(puzzle, size,
			puzzle->tables.clue_digits[clues[0]][clues[1]]);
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
	init_line_cells(&puzzle->tables, size);
	init_spots(&puzzle->tables, size);
	init_clue_digits(puzzle, size);
	puzzle->tables.clue_weight = (int)(SCORE_UNIT
			* solver_params(puzzle)->sel_clue_weight + 0.5);
	puzzle->tables.failure_weight = (int)(SCORE_UNIT
			* get_sel_failure_weight(solver_params(puzzle), size) + 0.5);
}
