/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_init.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_init.h"
#include "size_tables.h"
#include "entropy.h"
#include "node_init.h"
#include "probe_schedule.h"

/* Allocation-free initialization; storage must already be bound. */
int	init_puzzle_bound(t_solver_state *puzzle, int size)
{
	if (!puzzle || size < 1 || size > MAX_SIZE || !puzzle->run.solutions)
		return (0);
	puzzle->run.size = size;
	puzzle->run.squared_size = size * size;
	prepare_size_tables(puzzle);
	puzzle->run.nodes_visited = 0;
	puzzle->run.main_nodes_visited = 0;
	puzzle->run.prune_runs_count = 0;
	puzzle->run.pending_count = 0;
	puzzle->run.probe_runs_count = 0;
	puzzle->run.probe_count = 0;
	puzzle->run.failed_probe_count = 0;
	puzzle->run.node_stack_top = 0;
	puzzle->run.cur_node = &puzzle->run.node_stack[0];
	puzzle->run.cur_node->solver = puzzle;
	init_root_node(puzzle->run.cur_node, size);
	init_grid_entropy(puzzle->run.cur_node);
	mark_values(puzzle->run.cur_node, (1u << size) - 1);
	return (1);
}

void	set_puzzle_clue(t_solver_state *puzzle, int index, int value)
{
	int	pair;
	int	size;

	size = puzzle->run.size;
	pair = index - (index / size / 2) * size;
	if ((index / size) % 2 == 0)
		puzzle->run.constraint_pairs[pair].fwd_val = value;
	else
	{
		pair -= size;
		puzzle->run.constraint_pairs[pair].bwd_val = value;
	}
	puzzle->run.clued_lines &= ~(1u << pair);
	if (puzzle->run.constraint_pairs[pair].fwd_val
		|| puzzle->run.constraint_pairs[pair].bwd_val)
		puzzle->run.clued_lines |= 1u << pair;
}
