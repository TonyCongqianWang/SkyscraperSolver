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

void	shrink_places(t_solver_state *puzzle, int line, int digit, int removed)
{
	t_u16	*places;

	places = &puzzle->run.cur_node->places[line][digit];
	*places &= ~removed;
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
		shrink_places(puzzle, at->lines[0], digit, 1 << at->places[0]);
		shrink_places(puzzle, at->lines[1], digit, 1 << at->places[1]);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
	}
}

void	remove_places(t_solver_state *puzzle, int line, int digit, int places)
{
	int	crossing;
	int	i;

	crossing = puzzle->run.size;
	if (line >= puzzle->run.size)
		crossing = 0;
	shrink_places(puzzle, line, digit, places);
	while (places)
	{
		i = lowest_bit(places);
		places &= places - 1;
		shrink_cell(puzzle, puzzle->tables.line_cells[line][i], 1 << digit);
		shrink_places(puzzle, crossing + i, digit,
			1 << (line - puzzle->run.size * !crossing));
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
	}
}
