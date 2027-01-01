/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_domain.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "root_domain.h"
#include "node_selection.h"
#include <string.h>

static void	init_lines(t_solver_state *puzzle)
{
	t_node_state	*node;
	int				line;

	node = puzzle->run.cur_node;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		node->open_cells[line] = puzzle->run.size;
		node->unfilled_lines |= 1ULL << line;
		node->open_clues |= puzzle->tables.active_clues[
			puzzle->run.clues[line][0]][puzzle->run.clues[line][1]] << line;
	}
	init_line_scores(puzzle);
}

void	init_root_domain(t_solver_state *puzzle)
{
	int	i;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	memset(puzzle->run.cur_node, 0, sizeof(*puzzle->run.cur_node));
	i = -1;
	while (++i < WORD_COUNT)
		puzzle->run.cur_node->unplaced[i] = puzzle->tables.all_spots[i];
	init_lines(puzzle);
	init_layers(puzzle);
}
