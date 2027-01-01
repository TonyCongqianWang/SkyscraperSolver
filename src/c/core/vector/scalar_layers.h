/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   scalar_layers.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SCALAR_LAYERS_H
# define SCALAR_LAYERS_H
# include "puzzle_structs.h"
# include "bit_ops.h"

/* See vectors.h. */

static inline __attribute__((always_inline)) void
	keep_spots(t_u64 *words, const t_u64 *kept)
{
	int	i;

	i = -1;
	while (++i < WORD_COUNT)
		words[i] &= kept[i];
}

static inline __attribute__((always_inline)) void
	keep_common(t_u64 *words, const t_u64 *a, const t_u64 *b, const t_u64 *c)
{
	int	i;

	i = -1;
	while (++i < WORD_COUNT)
		words[i] &= a[i] & b[i] & c[i];
}

/*
** By adding up the layers of a word: once has a bit where some layer has a
** candidate, twice where several do. In pairs, the ninth alone.
*/
static inline __attribute__((always_inline)) t_u64
	add_layers(const t_layer *layers, int word, int layer_count, t_u64 *twice)
{
	t_u64	once;
	t_u64	next;
	int		i;

	once = layers[0][word] | layers[1][word];
	*twice = layers[0][word] & layers[1][word];
	i = 2;
	while (i < 8)
	{
		next = layers[i][word] | layers[i + 1][word];
		*twice |= (layers[i][word] & layers[i + 1][word]) | (once & next);
		once |= next;
		i += 2;
	}
	if (layer_count <= 8)
		return (once);
	*twice |= once & layers[8][word];
	return (once | layers[8][word]);
}

static inline __attribute__((always_inline)) int
	find_singles(const t_node_state *node, int layer_count, t_u64 *singles)
{
	t_u64	twice;
	t_u64	empty;
	int		word;

	empty = 0;
	word = -1;
	while (++word < WORD_COUNT)
	{
		empty |= node->unplaced[word] & ~add_layers(
				(const t_layer *)node->layers, word, layer_count, &twice);
		singles[word] = node->unplaced[word] & ~twice;
	}
	return (!empty);
}

static inline __attribute__((always_inline)) t_u32
	find_filled(const char *bytes)
{
	t_u64	word;
	int		i;

	word = 0;
	i = -1;
	while (++i < 8)
		word |= (t_u64)(t_u8)bytes[i] << 8 * i;
	return (gather_bits(used_bytes(word)) | (t_u32)(bytes[8] != 0) << 8);
}

#endif
