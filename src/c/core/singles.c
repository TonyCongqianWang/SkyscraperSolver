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

/*
** The spots with one candidate that is not placed yet, by adding up the
** layers: once has a bit where some layer has a candidate, twice where several
** do. The layers are added in pairs, the ninth alone. All views at once, a word
** each. Returns 0 if such a spot has no candidate.
*/
static inline __attribute__((always_inline)) int
	find_singles(const t_node_state *node, int layer_count, t_u64 *singles)
{
	const t_words	*layers;
	t_words			once;
	t_words			twice;
	t_words			next;
	int				i;

	layers = (const t_words *)node->layers;
	once = layers[0] | layers[1];
	twice = layers[0] & layers[1];
	i = 2;
	while (i < layer_count)
	{
		next = layers[i];
		if (i < 8)
		{
			next |= layers[i + 1];
			twice |= layers[i] & layers[i + 1];
		}
		twice |= once & next;
		once |= next;
		i += 2;
	}
	*(t_words *)singles = *(const t_words *)node->unplaced & ~twice;
	once = *(const t_words *)node->unplaced & ~once;
	return (!(once[0] | once[1] | once[2] | once[3]));
}

/* Digit k of the binary number of the layer that has a spot which one has. */
static inline __attribute__((always_inline)) void
	number_layers(const t_layer *layers, int word, int layer_count,
		t_u64 *numbers)
{
	numbers[0] = layers[1][word] | layers[3][word] | layers[5][word]
		| layers[7][word];
	numbers[1] = layers[2][word] | layers[3][word] | layers[6][word]
		| layers[7][word];
	numbers[2] = layers[4][word] | layers[5][word] | layers[6][word]
		| layers[7][word];
	numbers[3] = 0;
	if (layer_count > 8)
		numbers[3] = layers[8][word];
}

/*
** Places all singles of a word. One can take the candidate of a later one,
** which is a contradiction. In the border word, one can show in several views.
*/
static inline __attribute__((always_inline)) int
	place_word(t_solver_state *puzzle, int word, int layer_count,
		t_u64 singles)
{
	t_node_state	*node;
	t_u64			numbers[4];
	int				layer;
	int				bit;

	node = puzzle->run.cur_node;
	number_layers((const t_layer *)node->layers, word, layer_count, numbers);
	while (singles)
	{
		bit = lowest_long_bit(singles);
		layer = (numbers[0] >> bit & 1) | (numbers[1] >> bit & 1) << 1
			| (numbers[2] >> bit & 1) << 2 | (numbers[3] >> bit & 1) << 3;
		if (!(node->layers[layer][word] >> bit & 1))
			return (0);
		place(puzzle, get_in_word(word, layer, bit));
		singles &= singles - 1;
		if (word == BORDER)
			singles &= node->unplaced[BORDER];
	}
	return (1);
}

/*
** The digits of the cells first, as they give the most singles. Looks again
** after each word that had some, as placing them changes the others.
*/
static inline __attribute__((always_inline)) int
	place_all(t_solver_state *puzzle, int layer_count)
{
	t_layer	singles;
	int		is_possible;

	is_possible = 1;
	while (is_possible)
	{
		if (!find_singles(puzzle->run.cur_node, layer_count, singles))
			return (0);
		if (singles[DIGIT])
			is_possible = place_word(puzzle, DIGIT, layer_count,
					singles[DIGIT]);
		else if (singles[COLUMN])
			is_possible = place_word(puzzle, COLUMN, layer_count,
					singles[COLUMN]);
		else if (singles[ROW])
			is_possible = place_word(puzzle, ROW, layer_count, singles[ROW]);
		else if (layer_count > 8 && singles[BORDER])
			is_possible = place_word(puzzle, BORDER, layer_count,
					singles[BORDER]);
		else
			return (1);
	}
	return (0);
}

int	place_singles(t_solver_state *puzzle)
{
	if (puzzle->run.size < MAX_SIZE)
		return (place_all(puzzle, 8));
	return (place_all(puzzle, MAX_SIZE));
}
