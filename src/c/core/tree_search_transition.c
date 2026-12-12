/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   tree_search_transition.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "tree_search.h"
#include "lookahead_dive.h"
#include "search_result.h"
#include "solution_info.h"
#include "node_selection_cache.h"

/*
** Branching scores only take observations from one-assignment probes; a
** deeper probe of either side prunes but leaves the scores alone.
*/
static void	execute_probe_transition(t_solver_state *puzzle,
				t_search_frame *frame)
{
	t_probe_result				result;
	t_result_transition			transition;
	const t_lookahead_config	*config;
	int							depth;

	config = frame->probe_config;
	transition.next = frame->next;
	transition.is_neg = (frame->probe_pass == LOOKAHEAD_NEG);
	depth = config->depth.positive;
	if (transition.is_neg)
		depth = config->depth.negative;
	if (transition.is_neg)
		result = probe_exclusion(puzzle, frame->next, depth, g_check_constr);
	else
		result = probe_assumption(puzzle, frame->next, depth,
				config->check_mode);
	if (result.status == DIVE_PASS && depth == 1)
		node_order_record_probe(puzzle->run.cur_node, frame->next,
			frame->probe_pass, result.remaining_entropy);
	consume_child_result(puzzle, &transition, &result.outcome,
		&frame->node_sols);
}

static void	execute_dfs_transition(t_solver_state *puzzle, int *d,
				t_search_frame *frames)
{
	descend_to_child(puzzle, d, frames);
	if (has_reached_terminal_state(puzzle->run.cur_node))
	{
		frames[*d].node_sols = handle_leaf_node(puzzle);
		backtrack_to_parent(puzzle, d, frames);
	}
	else
	{
		init_sol_info(&frames[*d].node_sols, 1, 0);
	}
}

void	execute_search_transition(t_solver_state *puzzle, int *d,
			t_search_frame *frames)
{
	if (puzzle->run.cur_node->search_policy.mode == SEARCH_LOOKAHEAD)
		execute_probe_transition(puzzle, &frames[*d]);
	else
		execute_dfs_transition(puzzle, d, frames);
}
