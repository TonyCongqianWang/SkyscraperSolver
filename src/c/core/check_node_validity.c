/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   check_node_validity.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/02 23:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/02 23:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "check_node_validity.h"
#include "constraint_checking.h"
#include "prune_check_constr.h"
#include "work_instrumentation.h"
#include "bit_ops.h"

/*
** Checks one dirty line, unless its positions have not changed since its last
** fixpoint. While the grid holds enough entropy the line runs line support,
** which removes candidates; below that only the cheaper clue-bound check,
** which line support implies, unless line support costs no more there.
*/
static void	process_dirty_line(t_solver_state *puzzle, int line)
{
	t_node_state	*node;

	node = puzzle->run.cur_node;
	if ((node->domain.exact_lines >> line) & 1u)
		return ;
	if (node->domain.remaining_entropy
		>= node->search_policy.support_min_entropy
		|| is_line_small(puzzle, line))
		solve_line(puzzle, line);
	else if (!check_line_clues(puzzle, line))
		node->domain.is_invalid = 1;
}

/*
** lowest_bit_idx reads only the low MAX_SIZE bits through its lookup table,
** so the up to 2 * MAX_SIZE line bits are searched in two halves.
*/
static int	lowest_line(unsigned int lines)
{
	unsigned int	low;

	low = lines & ((1u << MAX_SIZE) - 1);
	if (low)
		return (lowest_bit_idx((int)low));
	return (MAX_SIZE + lowest_bit_idx((int)(lines >> MAX_SIZE)));
}

/*
** Visibility propagation over the dirty lines: each round takes the lines
** queued so far, in ascending order; lines that gain assignments while it
** runs form the next round. Returns whether the node is still valid.
*/
int	check_node_validity(t_solver_state *puzzle)
{
	t_node_state	*node;
	unsigned int	lines;

	node = puzzle->run.cur_node;
	while (node->dirty_lines != 0 && !node->domain.is_invalid)
	{
		lines = node->dirty_lines;
		node->dirty_lines = 0;
		while (lines != 0 && !node->domain.is_invalid)
		{
			work_add(&puzzle->work, WORK_DIRTY_CONSTRAINT_ENTRY, 1);
			process_dirty_line(puzzle, lowest_line(lines));
			lines &= lines - 1;
		}
	}
	return (!node->domain.is_invalid);
}
