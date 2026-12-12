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
#include "cell_distance.h"
#include "node_selection_cache.h"
#include "entropy.h"
#include "node_init.h"
#include "params_math.h"
#include "params_depth_arrays.h"
#include "node_selection_score.h"

static void	init_constraint(t_solver_state *puzzle, int idx, int size);
static void	init_puzzle_entropy(t_solver_state *puzzle, int size);

static void	init_puzzle_entropy(t_solver_state *puzzle, int size)
{
	t_node_state	*node;

	ensure_depth_arrays(size, puzzle->run.squared_size);
	node = puzzle->run.cur_node;
	puzzle->run.max_entropy = compute_max_entropy(size);
	init_entropy_deltas(puzzle, size);
	node->domain.remaining_entropy = puzzle->run.max_entropy;
}

static void	init_constraints_all(t_solver_state *puzzle, int size)
{
	int		idx;

	idx = 0;
	while (idx < 2 * size)
	{
		init_constraint(puzzle, idx, size);
		idx++;
	}
}

/* Allocation-free initialization; storage must already be bound. */
int	init_puzzle_bound(t_solver_state *puzzle, int size)
{
	if (!puzzle || size < 1 || size > MAX_SIZE || !puzzle->run.solutions)
		return (0);
	puzzle->run.search_failed = 0;
	puzzle->run.size = size;
	puzzle->run.squared_size = size * size;
	init_given_grid(puzzle);
	puzzle->run.selection_lut = make_selection_lut(size,
			get_sel_power_cell(size), get_sel_power_constr(size),
			get_sel_weight_cell_constr_ratio(size));
	init_cell_distance_order(puzzle, size);
	puzzle->run.constr_max_entropy = size * get_log2_scaled(size)
		* get_weight_constr(size) / ENTROPY_SCALE;
	puzzle->run.nodes_visited = 0;
	puzzle->run.main_nodes_visited = 0;
	puzzle->run.prune_runs_count = 0;
	init_order_stacks(puzzle);
	puzzle->run.node_stack_top = 0;
	puzzle->run.cur_node = &puzzle->run.node_stack[0];
	puzzle->run.cur_node->solver = puzzle;
	init_root_node(puzzle->run.cur_node, size);
	init_constraints_all(puzzle, size);
	init_puzzle_entropy(puzzle, size);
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
		puzzle->run.constraint_pairs[pair - size].bwd_val = value;
}

static void	init_constraint(t_solver_state *puzzle, int idx, int size)
{
	int		sub_index;
	int		grid_index;

	sub_index = 0;
	grid_index = 0;
	puzzle->run.constraint_pairs[idx].fwd_val = 0;
	puzzle->run.constraint_pairs[idx].bwd_val = 0;
	while (sub_index < size)
	{
		if (idx < size)
			grid_index = idx + sub_index * size;
		else if (idx < 2 * size)
			grid_index = (idx % size) * size + sub_index;
		puzzle->run.cur_node->domain.constrs.positions[idx][sub_index]
			= (1 << size) - 1;
		puzzle->run.constraint_pairs[idx].grid_indeces[sub_index] = grid_index;
		puzzle->run.grid_constr_map[grid_index][idx / size] = idx;
		sub_index++;
	}
}
