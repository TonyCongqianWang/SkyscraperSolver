/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_domain.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef ROOT_DOMAIN_H
# define ROOT_DOMAIN_H
# include "puzzle_structs.h"

/*
** The layers while they are built, with a border for each view: one word for
** all of them would slow this down. lines has what the clues of each line
** leave of its cells.
*/
typedef struct s_root_layers
{
	const t_u16	*lines[MAX_LINE_COUNT];
	t_u64		squares[VIEW_COUNT][MAX_SIZE];
	t_u64		borders[VIEW_COUNT][MAX_SIZE];
}		t_root_layers;

/* A layer of all views, with their borders in one word. */
static inline void
	join_views(const t_root_layers *root, int i, t_u64 *layer)
{
	layer[COLUMN] = root->squares[COLUMN][i];
	layer[ROW] = root->squares[ROW][i];
	layer[DIGIT] = root->squares[DIGIT][i];
	layer[BORDER] = root->borders[COLUMN][i] << BORDER_BITS * COLUMN
		| root->borders[ROW][i] << BORDER_BITS * ROW
		| root->borders[DIGIT][i] << BORDER_BITS * DIGIT;
}

/*
** Sets up the root. init_layers does its candidates: the digits that the given
** of a cell and the clues of its lines leave, whatever the other cells hold.
*/
void	init_root_domain(t_solver_state *puzzle);
void	init_layers(t_solver_state *puzzle);

#endif
