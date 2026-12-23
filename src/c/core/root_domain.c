/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_domain.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "root_domain.h"
#include "grid_availability.h"
#include "singles_queue.h"
#include "bit_ops.h"
#include <string.h>

/*
** The values each line leaves its cells by its clue bounds and by the values
** given in it, then the given cells' own values.
*/
static void	limit_line(const t_solver_state *puzzle, int line, int *values)
{
	const t_constraint_pair	*pair;
	const int				*cells;
	int						given;
	int						i;

	pair = &puzzle->run.constraint_pairs[line];
	cells = puzzle->tables.line_cells[line];
	given = 0;
	i = -1;
	while (++i < puzzle->run.size)
		given |= 1 << puzzle->run.given_grid[cells[i]];
	given >>= 1;
	i = -1;
	while (++i < puzzle->run.size)
	{
		if (puzzle->run.given_grid[cells[i]])
			values[cells[i]] &= 1 << (puzzle->run.given_grid[cells[i]] - 1);
		else
			values[cells[i]] &= ~given;
		values[cells[i]] &= puzzle->tables.clue_values[pair->fwd_val][i]
			& puzzle->tables.clue_values[pair->bwd_val][
			puzzle->run.size - 1 - i];
	}
}

static void	set_root_cell(t_node_state *node, int cell, int values)
{
	int	col;
	int	row;
	int	val;
	int	entropy;

	col = cell % node->size;
	row = cell / node->size;
	node->domain.valid_val_bmps[cell] = values;
	entropy = node->solver->tables.cell_entropy_cum[bit_count(values)];
	node->domain.remaining_entropy += entropy;
	node->domain.cell_entropy[col] += entropy;
	node->domain.cell_entropy[node->size + row] += entropy;
	while (values)
	{
		val = lowest_bit_idx(values);
		values &= values - 1;
		node->domain.constrs.positions[col][val] |= 1 << row;
		node->domain.constrs.positions[node->size + row][val] |= 1 << col;
	}
}

/*
** The domain before the search, written at once: the candidates left by the
** givens and by what each clue rules out whatever the rest of its line
** holds. The singles among them, the givens included, are then placed.
*/
void	init_root_domain(t_solver_state *puzzle)
{
	int				values[MAX_CELL_COUNT];
	t_node_state	*node;
	int				i;

	node = puzzle->run.cur_node;
	memset(&node->domain.constrs, 0, sizeof(node->domain.constrs));
	memset(node->domain.cell_entropy, 0, sizeof(node->domain.cell_entropy));
	memset(node->domain.digit_entropy, 0, sizeof(node->domain.digit_entropy));
	node->domain.remaining_entropy = 0;
	i = -1;
	while (++i < puzzle->run.squared_size)
		values[i] = (1 << node->size) - 1;
	i = -1;
	while (++i < 2 * node->size)
		limit_line(puzzle, i, values);
	i = -1;
	while (++i < puzzle->run.squared_size)
		set_root_cell(node, i, values[i]);
	queue_root_singles(node);
	drain_singles(node);
}
