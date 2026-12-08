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
#include "push_dirty_constraints.h"
#include "constraint_selection.h"
#include "constraint_checking.h"
#include "prune_check_constr.h"
#include "math_utils.h"
#include "work_instrumentation.h"
#include "bit_ops.h"

/*
** Checks both clue directions of a dirty line, then runs exact line support
** on the line once.
*/
static void	process_dirty_line(t_solver_state *puzzle, int line,
		t_check_mode mode)
{
	t_node_state	*node;

	node = puzzle->cur_node;
	set_active_constraint(puzzle, line);
	if (mode.run_constr && !check_active_constr(puzzle))
		node->domain.is_invalid = 1;
	reverse_constr_direction(puzzle);
	if (mode.run_constr && !node->domain.is_invalid
		&& !check_active_constr(puzzle))
		node->domain.is_invalid = 1;
	if (node->domain.is_invalid)
		return ;
	if (mode.run_prop
		&& node->domain.remaining_entropy >= mode.constr.global_min_entropy)
		process_constraint(puzzle, line, node->size, &mode.constr);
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

static t_check_mode	get_pass_mode(t_solver_state *puzzle, t_check_mode mode,
		int iter)
{
	int	req_entropy;

	if (iter == 0)
		return (mode);
	req_entropy = (int)((double)mode.continue_min_entropy
			* (1.0 + mode.continue_slope * (double)iter));
	if (puzzle->cur_node->domain.remaining_entropy >= req_entropy)
		return (mode);
	return (g_check_constr);
}

const t_check_mode	g_check_constr = {
	1, 0, 0, 0.0, {0.35, 0.70, 0}};

/*
** Visibility propagation over the dirty lines: each round takes the lines
** queued so far, in ascending order; lines that gain assignments while it
** runs form the next round. Returns whether the node is still valid.
*/
int	propagate_dirty_lines(t_solver_state *puzzle, t_check_mode mode)
{
	unsigned int	lines;
	int				iter;
	t_check_mode	cur_mode;

	iter = 0;
	while (puzzle->cur_node->dirty_lines != 0
		&& !puzzle->cur_node->domain.is_invalid)
	{
		lines = puzzle->cur_node->dirty_lines;
		puzzle->cur_node->dirty_lines = 0;
		cur_mode = get_pass_mode(puzzle, mode, iter++);
		while (lines != 0 && !puzzle->cur_node->domain.is_invalid)
		{
			work_add(WORK_DIRTY_CONSTRAINT_ENTRY, 1);
			process_dirty_line(puzzle, lowest_line(lines), cur_mode);
			lines &= lines - 1;
		}
	}
	return (!puzzle->cur_node->domain.is_invalid);
}

int	check_node_validity(t_solver_state *puzzle)
{
	return (propagate_dirty_lines(puzzle,
			select_search_check_mode(puzzle->cur_node)));
}
