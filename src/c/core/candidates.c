/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidates.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "candidates.h"
#include "bit_ops.h"

/*
** Every cell and every line's digit becomes single at most once in a node,
** so MAX_SINGLES bounds the queue.
*/
void	queue_single(t_solver_state *puzzle, int cell, int digit)
{
	puzzle->run.singles[puzzle->run.single_count].cell = cell;
	puzzle->run.singles[puzzle->run.single_count++].digit = digit;
}

void	remove_place(t_solver_state *puzzle, int line, int digit, int place)
{
	t_u16	*places;

	places = &puzzle->run.cur_node->places[line][digit];
	*places &= ~(1 << place);
	if (!*places)
		puzzle->run.is_invalid = 1;
	else if (!(*places & (*places - 1)))
		queue_single(puzzle,
			puzzle->tables.line_cells[line][lowest_bit(*places)], digit);
}

void	shrink_cell(t_solver_state *puzzle, int cell, int digits)
{
	t_u16	*left;

	left = &puzzle->run.cur_node->cells[cell];
	*left &= ~digits;
	if (!*left)
		puzzle->run.is_invalid = 1;
	else if (!(*left & (*left - 1)))
		queue_single(puzzle, cell, lowest_bit(*left));
}

void	remove_digits(t_solver_state *puzzle, int cell, int digits)
{
	const t_cell	*at;
	int				digit;

	at = &puzzle->tables.cells[cell];
	shrink_cell(puzzle, cell, digits);
	while (digits)
	{
		digit = lowest_bit(digits);
		digits &= digits - 1;
		remove_place(puzzle, at->lines[0], digit, at->places[0]);
		remove_place(puzzle, at->lines[1], digit, at->places[1]);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
	}
}
