/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   vector_layers.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VECTOR_LAYERS_H
# define VECTOR_LAYERS_H
# include "puzzle_structs.h"
# include "byte_vectors.h"
# include <string.h>

/* See vectors.h. One vector holds a layer of all views. */

static inline __attribute__((always_inline)) void
	keep_spots(t_u64 *words, const t_u64 *kept)
{
	*(t_words *)words &= *(const t_words *)kept;
}

static inline __attribute__((always_inline)) void
	keep_common(t_u64 *words, const t_u64 *a, const t_u64 *b, const t_u64 *c)
{
	*(t_words *)words &= *(const t_words *)a & *(const t_words *)b
		& *(const t_words *)c;
}

/*
** By adding up the layers: once has a bit where some layer has a candidate,
** twice where several do. In pairs, the ninth alone.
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
	next = *(const t_words *)node->unplaced;
	*(t_words *)singles = next & ~twice;
	once = next & ~once;
	return (!(once[0] | once[1] | once[2] | once[3]));
}

static inline __attribute__((always_inline)) t_u32
	find_filled(const char *bytes)
{
	t_bytes	vector;

	memcpy(&vector, bytes, sizeof(vector));
	return (~get_marks((t_bytes)(vector == 0)) & 0x1ff);
}

#endif
