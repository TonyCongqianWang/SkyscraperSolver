/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   placement.h                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PLACEMENT_H
# define PLACEMENT_H
# include "spots.h"

/*
** Removes the candidates that a placed one rules out from its layer in a view.
** Those of its spot in other layers are left (puzzle_structs.h).
*/
static inline __attribute__((always_inline)) void
	place_in_view(t_solver_state *puzzle, t_candidate candidate, int view,
		int has_border)
{
	t_node_state	*node;
	t_spot			spot;

	node = puzzle->run.cur_node;
	spot = get_spot(candidate, view);
	node->layers[view][spot.layer]
		&= ~puzzle->tables.crosses[0][spot.y][spot.x];
	node->unplaced[view] &= ~puzzle->tables.spots[0][spot.y][spot.x];
	if (!has_border)
		return ;
	node->layers[BORDER][spot.layer]
		&= ~(puzzle->tables.crosses[1][spot.y][spot.x] << BORDER_BITS * view);
	node->unplaced[BORDER]
		&= ~(puzzle->tables.spots[1][spot.y][spot.x] << BORDER_BITS * view);
}

/*
** Its column and row are touched and have a cell less to fill. Defined here as
** it is worth an own copy with and without a border.
*/
static inline __attribute__((always_inline)) void
	place(t_solver_state *puzzle, t_candidate candidate, int has_border)
{
	t_node_state	*node;
	int				lines[2];

	place_in_view(puzzle, candidate, COLUMN, has_border);
	place_in_view(puzzle, candidate, ROW, has_border);
	place_in_view(puzzle, candidate, DIGIT, has_border);
	node = puzzle->run.cur_node;
	lines[0] = candidate.at[COLUMN];
	lines[1] = puzzle->run.size + candidate.at[ROW];
	node->dirty_lines |= 1ULL << lines[0] | 1ULL << lines[1];
	node->open_cells[lines[0]]--;
	node->open_cells[lines[1]]--;
	node->unfilled_lines &= ~((t_u64)(!node->open_cells[lines[0]]) << lines[0]
			| (t_u64)(!node->open_cells[lines[1]]) << lines[1]);
	work_add(&puzzle->work, WORK_ASSIGNMENT, 1);
}

/* Not from the view done, where the caller did it; VIEW_COUNT for none. */
static inline __attribute__((always_inline)) void
	remove_candidate(t_solver_state *puzzle,
						t_candidate candidate, int done)
{
	t_node_state	*node;
	t_spot			spot;
	int				view;
	int				part;

	node = puzzle->run.cur_node;
	view = -1;
	while (++view < VIEW_COUNT)
	{
		if (view == done)
			continue ;
		spot = get_spot(candidate, view);
		part = get_part(spot.y, spot.x);
		node->layers[view + part * (BORDER - view)][spot.layer]
			&= ~(puzzle->tables.spots[part][spot.y][spot.x]
				<< part * BORDER_BITS * view);
	}
	work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
}

/* The candidate of a layer at a bit of the square or, if so, the border. */
static inline __attribute__((always_inline)) t_candidate
	get_candidate(int view, int layer, int is_border, int bit)
{
	t_candidate	candidate;
	int			is_side;
	int			x;
	int			y;

	x = bit & 7;
	y = bit >> 3;
	if (is_border)
	{
		is_side = bit >= BORDER_SIDE;
		x = bit + is_side * (MAX_SIZE - 1 - bit);
		y = MAX_SIZE - 1 + is_side * (bit - BORDER_SIDE - MAX_SIZE + 1);
	}
	candidate.at[view] = layer;
	candidate.at[view == COLUMN] = x;
	candidate.at[DIGIT - (view == DIGIT)] = y;
	return (candidate);
}

/* The same by the word, where the last holds the borders of all views. */
static inline __attribute__((always_inline)) t_candidate
	get_in_word(int word, int layer, int bit)
{
	int	view;

	if (word != BORDER)
		return (get_candidate(word, layer, 0, bit));
	view = (bit >= BORDER_BITS) + (bit >= 2 * BORDER_BITS);
	return (get_candidate(view, layer, 1, bit - BORDER_BITS * view));
}

#endif
