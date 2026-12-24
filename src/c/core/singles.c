/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   singles.c                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "placement.h"
#include "bit_ops.h"

#define CONTRADICTION -1
#define NOTHING 0
#define PLACED 1

/*
** The spots with one candidate that is not placed yet, by adding up the
** layers: once has a bit where some layer has a candidate, twice where several
** do. The layers are added in pairs, the ninth alone. Returns 0 if a spot has
** none.
*/
static inline __attribute__((always_inline)) int
	find_singles(const t_solver_state *puzzle, const t_scan *scan,
		t_u64 *singles)
{
	const t_u64	*layers;
	t_u64		once;
	t_u64		twice;
	t_u64		pair;
	int			i;

	layers = puzzle->run.cur_node->parts[scan->part].layers[scan->view];
	once = 0;
	twice = 0;
	i = 0;
	while (i < 8)
	{
		pair = layers[i] | layers[i + 1];
		twice |= (layers[i] & layers[i + 1]) | (once & pair);
		once |= pair;
		i += 2;
	}
	if (scan->part_count > 1)
	{
		twice |= once & layers[8];
		once |= layers[8];
	}
	*singles = puzzle->run.cur_node->parts[scan->part].unplaced[scan->view]
		& ~twice;
	return (!(puzzle->tables.squares[scan->part] & ~once));
}

/*
** The layer that has a spot which only one has. All layers are read, as a
** search for that one costs mispredicted jumps.
*/
static inline __attribute__((always_inline)) int
	find_layer(const t_u64 *layers, int layer_count, int bit)
{
	int	layer;
	int	i;

	layer = 0;
	i = 0;
	while (++i < layer_count)
		layer += (int)(layers[i] >> bit & 1) * i;
	return (layer);
}

/* One single can take the candidate of a later one. */
static inline __attribute__((always_inline)) int
	place_found(t_solver_state *puzzle, const t_scan *scan)
{
	const t_u64	*layers;
	t_placement	placement;
	t_u64		singles;
	int			layer;
	int			bit;

	if (!find_singles(puzzle, scan, &singles))
		return (CONTRADICTION);
	if (!singles)
		return (NOTHING);
	layers = puzzle->run.cur_node->parts[scan->part].layers[scan->view];
	while (singles)
	{
		bit = lowest_long_bit(singles);
		singles &= singles - 1;
		layer = find_layer(layers, 7 + scan->part_count, bit);
		if (!(layers[layer] >> bit & 1))
			return (CONTRADICTION);
		placement = (t_placement){get_candidate(scan, layer, bit), scan->view,
			scan->part_count};
		place(puzzle, &placement);
	}
	return (PLACED);
}

/* The digits of the cells first, as they give the most singles. */
static inline __attribute__((always_inline)) int
	scan_views(t_solver_state *puzzle, int part, int part_count)
{
	int	result;

	result = place_found(puzzle, &(t_scan){DIGIT, part, part_count});
	if (result == NOTHING)
		result = place_found(puzzle, &(t_scan){COLUMN, part, part_count});
	if (result == NOTHING)
		result = place_found(puzzle, &(t_scan){ROW, part, part_count});
	return (result);
}

/* Starts over after each view that had singles. */
int	place_singles(t_solver_state *puzzle)
{
	int	result;

	result = PLACED;
	if (puzzle->run.size < MAX_SIZE)
	{
		while (result == PLACED)
			result = scan_views(puzzle, 0, 1);
	}
	while (result == PLACED)
	{
		result = scan_views(puzzle, 0, PART_COUNT);
		if (result == NOTHING)
			result = scan_views(puzzle, 1, PART_COUNT);
	}
	return (result == NOTHING);
}
