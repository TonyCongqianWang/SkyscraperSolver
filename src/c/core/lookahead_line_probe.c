/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   lookahead_line_probe.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/05 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/05 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "lookahead_line_probe.h"
#include "constraint_checking.h"
#include "solution_storage.h"
#include "solution_info.h"
#include "line_masks.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

/*
** Whether placing val at pos of line leaves every count there at two or
** more: each other candidate of the cell keeps two positions in the line,
** and each peer that loses val keeps two candidates and two positions of
** val in its perpendicular line. Counts fall at most once per grid
** operation and only a count falling to one queues a single (or, from one
** to zero, invalidates the node), so then the assignment changes nothing
** beyond the cell, its peers' val and the two lines' masks.
*/
static int	line_stays(const t_node_state *node, int line, int pos, int val)
{
	const t_u16	*positions;
	int			bits;
	int			k;

	positions = node->domain.constrs.positions[line];
	bits = node->domain.valid_val_bmps[line_cell_idx(line, pos, node->size)]
		& ~(1 << (val - 1));
	while (bits)
	{
		k = lowest_bit_idx(bits);
		bits &= bits - 1;
		if (bit_count(positions[k]) <= 2)
			return (0);
	}
	bits = positions[val - 1] & ~(1 << pos);
	while (bits)
	{
		k = lowest_bit_idx(bits);
		bits &= bits - 1;
		if (bit_count(node->domain.valid_val_bmps[line_cell_idx(line, k,
						node->size)]) <= 2 || bit_count(node->domain.constrs
				.positions[(line < node->size) * node->size + k][val - 1]) <= 2)
			return (0);
	}
	return (1);
}

/*
** Only positive one-assignment probes that probe_assumption would run, at
** valid nodes with more than two cells left (no probe can complete the
** grid), and
** whose assignment creates no single in either of the cell's lines.
*/
int	line_probe_applies(const t_solver_state *puzzle, t_node_transition next,
		int depth)
{
	const t_node_state	*node;
	int					size;

	node = puzzle->run.cur_node;
	size = node->size;
	work_add(&node->solver->work, WORK_DP_CANDIDATE_CHECK, 4 * size);
	return (depth == 1 && !node->domain.is_invalid
		&& node->domain.num_unset > 2
		&& line_stays(node, next.cell_idx % size, next.cell_idx / size,
			next.cell_val)
		&& line_stays(node, size + next.cell_idx / size,
			next.cell_idx % size, next.cell_val));
}

/* A passing probe marks its assignment, as mark_lookahead_leaf would. */
static void	mark_passed(t_node_state *node, t_node_transition next)
{
	t_lookahead_ctx	*ctx;

	ctx = node->lookahead_ctx;
	if (ctx && ctx->probe_pass == LOOKAHEAD_POS
		&& ctx->positive_probe_depth > 0)
		ctx->explored_assignments[next.cell_idx] |= 1U << (next.cell_val - 1);
}

/*
** The probe of line_probe_applies: the clue checks of the cell's column,
** then its row, with the cell holding only its value and the peers without
** it, as the probe node's validity check would see them. The outcome is the
** probe leaf's: exhausted and one level shallower when a clue fails.
*/
t_probe_result	line_probe(t_solver_state *puzzle, t_node_transition next)
{
	t_probe_result	result;
	t_node_state	*node;
	int				bit;
	int				ok;

	node = puzzle->run.cur_node;
	rollback_provisional_solution(puzzle);
	puzzle->run.lookahead_probes_count++;
	bit = 1 << (next.cell_val - 1);
	ok = check_line_clues_with(puzzle, next.cell_idx % node->size,
			next.cell_idx, bit)
		&& check_line_clues_with(puzzle, node->size
			+ next.cell_idx / node->size, next.cell_idx, bit);
	init_sol_info(&result.outcome, !ok, 0);
	result.outcome.min_valid_depth = node->tree.depth + ok;
	result.status = DIVE_PASS;
	result.remaining_entropy = -1;
	if (ok)
		mark_passed(node, next);
	else
	{
		result.status = DIVE_FAIL;
		puzzle->run.lookahead_failed_probes_count++;
	}
	return (result);
}
