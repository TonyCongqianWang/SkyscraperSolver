/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   lookahead.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "lookahead.h"
#include "bit_ops.h"
#include "candidate_rows.h"
#include "layer_rows.h"
#include "search_steps.h"
#include <string.h>

static int	get_digits(const t_solver_state *puzzle, int cell)
{
	return (get_column(get_candidates(puzzle->run.cur_node, COLUMN,
				cell % puzzle->run.size), cell / puzzle->run.size));
}

/* To the next cell, from this one on, that does not have too many digits. */
static void	find_cell(t_solver_state *puzzle, int cell)
{
	int	digits;

	digits = 0;
	while (cell < puzzle->run.squared_size)
	{
		digits = get_digits(puzzle, cell);
		if (digits && bit_count(digits) <= 2 * puzzle->run.restarts)
			break ;
		cell++;
	}
	puzzle->run.is_probing = cell < puzzle->run.squared_size;
	puzzle->run.probe.cell = cell;
	puzzle->run.probe.digits = digits;
	memset(&puzzle->run.probe.left, 0, sizeof(puzzle->run.probe.left));
}

void	start_lookahead(t_solver_state *puzzle)
{
	find_cell(puzzle, 0);
}

/* If the digits that failed settled the cell, the others were not probed. */
int	choose_probe(t_solver_state *puzzle, t_candidate *choice)
{
	t_probe	*probe;
	int		digits;

	probe = &puzzle->run.probe;
	digits = get_digits(puzzle, probe->cell);
	if (digits & probe->digits)
	{
		choice->at[COLUMN] = probe->cell % puzzle->run.size;
		choice->at[ROW] = probe->cell / puzzle->run.size;
		choice->at[DIGIT] = highest_bit(digits & probe->digits);
		probe->digits &= (1 << choice->at[DIGIT]) - 1;
		return (1);
	}
	if (digits)
		keep_only(puzzle, &probe->left);
	find_cell(puzzle, probe->cell + 1);
	return (0);
}

void	leave_probe(t_solver_state *puzzle)
{
	add_candidates(puzzle->run.cur_node, puzzle->run.size,
		&puzzle->run.probe.left);
	return_to(puzzle, 0);
}
