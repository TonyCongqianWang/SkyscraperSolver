/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   kept_path.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "kept_path.h"
#include "candidate_rows.h"
#include "layer_rows.h"
#include "search_steps.h"
#include <string.h>

void	keep_path(t_solver_state *puzzle)
{
	int	length;

	length = get_depth(puzzle);
	puzzle->run.kept_length = length;
	memcpy(puzzle->run.kept_choices, puzzle->run.choices,
		length * sizeof(*puzzle->run.choices));
	memcpy(puzzle->run.kept_nodes, puzzle->run.nodes + 1,
		length * sizeof(*puzzle->run.nodes));
}

static int	is_placed(const t_node_state *node, t_candidate candidate)
{
	int	column;
	int	row;

	column = candidate.at[COLUMN];
	row = candidate.at[ROW];
	return (!(get_row(get_unplaced(node, DIGIT), row) >> column & 1)
		&& get_row(get_line(node, ROW, row, 1), candidate.at[DIGIT])
		>> column & 1);
}

int	use_kept_path(t_solver_state *puzzle)
{
	t_candidate_rows	rows;
	int					i;

	i = puzzle->run.kept_used;
	if (i == puzzle->run.kept_length
		|| !is_placed(puzzle->run.cur_node, puzzle->run.kept_choices[i]))
		return (0);
	memset(&rows, 0, sizeof(rows));
	add_candidates(&puzzle->run.kept_nodes[i], puzzle->run.size, &rows);
	keep_only(puzzle, &rows);
	puzzle->run.kept_used++;
	return (1);
}
