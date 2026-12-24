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
** do. The layers are added in pairs, the ninth alone. Returns 0 if such a spot
** has none.
*/
static inline __attribute__((always_inline)) int
	find_singles(const t_node_state *node, int word, int layer_count,
		t_u64 *singles)
{
	const t_u64	*layers;
	t_u64		once;
	t_u64		twice;
	t_u64		pair;
	int			i;

	layers = node->layers[word];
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
	if (layer_count > 8)
	{
		twice |= once & layers[8];
		once |= layers[8];
	}
	*singles = node->unplaced[word] & ~twice;
	return (!(node->unplaced[word] & ~once));
}

/* Digit k of the binary number of the layer that has a spot which one has. */
static inline __attribute__((always_inline)) void
	number_layers(const t_u64 *layers, int layer_count, t_u64 *numbers)
{
	numbers[0] = layers[1] | layers[3] | layers[5] | layers[7];
	numbers[1] = layers[2] | layers[3] | layers[6] | layers[7];
	numbers[2] = layers[4] | layers[5] | layers[6] | layers[7];
	numbers[3] = 0;
	if (layer_count > 8)
		numbers[3] = layers[8];
}

/*
** Places all singles of a word. One can take the candidate of a later one. In
** the border word, one can show in several views.
*/
static inline __attribute__((always_inline)) int
	place_found(t_solver_state *puzzle, int word, int layer_count)
{
	t_node_state	*node;
	t_u64			numbers[4];
	t_u64			singles;
	int				layer;
	int				bit;

	node = puzzle->run.cur_node;
	if (!find_singles(node, word, layer_count, &singles))
		return (CONTRADICTION);
	if (!singles)
		return (NOTHING);
	number_layers(node->layers[word], layer_count, numbers);
	while (singles)
	{
		bit = lowest_long_bit(singles);
		layer = (numbers[0] >> bit & 1) | (numbers[1] >> bit & 1) << 1
			| (numbers[2] >> bit & 1) << 2 | (numbers[3] >> bit & 1) << 3;
		if (!(node->layers[word][layer] >> bit & 1))
			return (CONTRADICTION);
		place(puzzle, get_in_word(word, layer, bit), layer_count > 8);
		singles &= singles - 1;
		if (word == BORDER)
			singles &= node->unplaced[BORDER];
	}
	return (PLACED);
}

/*
** The digits of the cells first, as they give the most singles. Starts over
** after each word that had some.
*/
static inline __attribute__((always_inline)) int
	place_all(t_solver_state *puzzle, int layer_count)
{
	int	result;

	result = PLACED;
	while (result == PLACED)
	{
		result = place_found(puzzle, DIGIT, layer_count);
		if (result == NOTHING)
			result = place_found(puzzle, COLUMN, layer_count);
		if (result == NOTHING)
			result = place_found(puzzle, ROW, layer_count);
		if (result == NOTHING && layer_count > 8)
			result = place_found(puzzle, BORDER, layer_count);
	}
	return (result == NOTHING);
}

int	place_singles(t_solver_state *puzzle)
{
	if (puzzle->run.size < MAX_SIZE)
		return (place_all(puzzle, 8));
	return (place_all(puzzle, MAX_SIZE));
}
