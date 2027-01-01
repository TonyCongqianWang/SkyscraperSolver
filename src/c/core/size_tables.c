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
#include "node_selection.h"
#include "params_config.h"

static void	init_lines(t_size_tables *tables, int size)
{
	int	i;

	i = -1;
	while (++i < MAX_LINE_COUNT)
		tables->line_bits[i] = 1U << i;
	i = -1;
	while (++i < 256)
		tables->digit_columns[i] = spread_bits(i);
	tables->given_digits[0] = (1 << size) - 1;
	i = 0;
	while (++i <= size)
		tables->given_digits[i] = 1 << (i - 1);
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
	init_lines(&puzzle->tables, size);
	init_spots(&puzzle->tables, size);
	init_clue_digits(&puzzle->tables, size);
	puzzle->tables.clue_weight = (int)(SCORE_UNIT
			* solver_params(puzzle)->sel_clue_weight + 0.5);
	puzzle->tables.wait_clue = solver_params(puzzle)->check_wait_clue;
	puzzle->tables.restart_nodes
		= solver_params(puzzle)->search_restart_nodes;
	puzzle->tables.restart_levels
		= solver_params(puzzle)->search_restart_levels;
	puzzle->tables.distance_weight = (int)(SCORE_UNIT
			* solver_params(puzzle)->sel_distance_weight + 0.5);
	puzzle->tables.failure_weight = (int)(SCORE_UNIT
			* get_sel_failure_weight(solver_params(puzzle), size) + 0.5);
}
