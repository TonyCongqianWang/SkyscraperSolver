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
** Places a candidate. Defined here as it is worth an own copy for each number
** of parts and each view that finds singles: in that view, found_in, the
** candidate has its spot for itself. VIEW_COUNT stands for none.
*/
typedef struct s_placement
{
	t_candidate	candidate;
	int			found_in;
	int			part_count;
}		t_placement;

/* The candidates of the spot leave all layers. */
static inline __attribute__((always_inline)) void
	clear_spot(t_part *part, const t_placement *placement, int view,
		t_u64 spot)
{
	int	i;

	part->unplaced[view] &= ~spot;
	if (view == placement->found_in)
		return ;
	i = -1;
	while (++i < 7 + placement->part_count)
		part->layers[view][i] &= ~spot;
}

/*
** The candidate's own layer only loses the spots in its row and column. It is
** written once, at the end, so that nothing waits for it.
*/
static inline __attribute__((always_inline)) void
	place_in_view(t_solver_state *puzzle, const t_placement *placement,
		int view)
{
	t_part	*parts;
	t_spot	spot;
	t_u64	first;
	t_u64	second;

	parts = puzzle->run.cur_node->parts;
	spot = get_spot(placement->candidate, view);
	first = parts[0].layers[view][spot.layer]
		& ~puzzle->tables.crosses[0][spot.y][spot.x];
	second = parts[1].layers[view][spot.layer]
		& ~puzzle->tables.crosses[1][spot.y][spot.x];
	clear_spot(parts + (get_part(spot.y, spot.x)
			& (placement->part_count - 1)), placement, view,
		puzzle->tables.spots[spot.y][spot.x]);
	parts[0].layers[view][spot.layer] = first;
	if (placement->part_count > 1)
		parts[1].layers[view][spot.layer] = second;
}

/* Not from the view done, where the caller did it; VIEW_COUNT for none. */
static inline __attribute__((always_inline)) void
	remove_candidate(t_solver_state *puzzle,
						t_candidate candidate, int done)
{
	t_spot	spot;
	int		view;

	view = -1;
	while (++view < VIEW_COUNT)
	{
		if (view == done)
			continue ;
		spot = get_spot(candidate, view);
		puzzle->run.cur_node->parts[get_part(spot.y, spot.x)]
			.layers[view][spot.layer] &= ~puzzle->tables.spots[spot.y][spot.x];
	}
	work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
}

/* One part of all layers of a view. */
typedef struct s_scan
{
	int	view;
	int	part;
	int	part_count;
}		t_scan;

/* The candidate of a layer at the spot of a bit. */
static inline __attribute__((always_inline)) t_candidate
	get_candidate(const t_scan *scan, int layer,
								int bit)
{
	t_candidate	candidate;
	int			x;
	int			y;

	x = bit & 7;
	y = bit >> 3;
	if (scan->part && bit < SIDE_SHIFT)
	{
		x = bit;
		y = MAX_SIZE - 1;
	}
	else if (scan->part)
	{
		x = MAX_SIZE - 1;
		y = bit - SIDE_SHIFT;
	}
	candidate.at[scan->view] = layer;
	candidate.at[scan->view == COLUMN] = x;
	candidate.at[DIGIT - (scan->view == DIGIT)] = y;
	return (candidate);
}

/* Its column and row are touched and have a cell less to fill. */
static inline __attribute__((always_inline)) void
	place(t_solver_state *puzzle, const t_placement *placement)
{
	t_node_state	*node;
	int				lines[2];

	place_in_view(puzzle, placement, COLUMN);
	place_in_view(puzzle, placement, ROW);
	place_in_view(puzzle, placement, DIGIT);
	node = puzzle->run.cur_node;
	lines[0] = placement->candidate.at[COLUMN];
	lines[1] = puzzle->run.size + placement->candidate.at[ROW];
	node->dirty_lines |= 1ULL << lines[0] | 1ULL << lines[1];
	node->open_cells[lines[0]]--;
	node->open_cells[lines[1]]--;
	node->unfilled_lines &= ~((t_u64)(!node->open_cells[lines[0]]) << lines[0]
			| (t_u64)(!node->open_cells[lines[1]]) << lines[1]);
	work_add(&puzzle->work, WORK_ASSIGNMENT, 1);
}

#endif
