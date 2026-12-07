/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_strat_bucket.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/09/03 14:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/09/03 14:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_strat_bucket.h"
#include "prune_strat_cfg_setup.h"
#include "prune_method_lines.h"
#include "pruning_schedule.h"
#include "pruning_routines.h"
#include "pruning_configs.h"
#include "entropy.h"
#include "math_utils.h"
#include "params_depth_arrays.h"

static void	populate_limits(t_prune_limits *lim, int b)
{
	lim->lh_continue_min_entropy = g_depth_lookahead_continue_min_entropy[b];
	lim->lh_continue_slope = g_depth_lookahead_continue_slope[b];
	lim->constr_local_min_entropy = g_depth_constr_local_min_entropy[b];
	lim->constr_local_max_entropy = g_depth_constr_local_max_entropy[b];
	lim->constr_global_min_entropy = g_depth_constr_global_min_entropy[b];
	lim->lh_constr_local_min_entropy
		= g_depth_lookahead_constr_local_min_entropy[b];
	lim->lh_constr_local_max_entropy
		= g_depth_lookahead_constr_local_max_entropy[b];
	lim->lh_constr_global_min_entropy
		= g_depth_lookahead_constr_global_min_entropy[b];
}

static void	build_cfg(t_solver_state *puzzle, t_prune_routine_cfg *cfg,
				int method, int b)
{
	t_prune_limits		lim;

	init_prune_cfg(cfg, method, puzzle->cur_node->tree.lookahead_depth,
		puzzle->size);
	populate_limits(&lim, b);
	setup_scheduled_prune_cfg(cfg, &lim, puzzle->size);
}

static double	calc_period(t_solver_state *puzzle, t_node_state *node, int b)
{
	double	raw;
	int		rem;

	rem = node->domain.remaining_entropy;
	if (rem < 1)
		rem = 1;
	raw = (double)(puzzle->max_entropy - rem) / rem;
	return (g_depth_period_coef_scale[b] * dpow075_approx(raw)
		+ g_depth_period_coef_unset[b]
		* (puzzle->squared_size - node->domain.num_unset));
}

static int	is_prunable(const t_node_state *node, int b)
{
	return (!node->domain.is_invalid && !node->domain.is_complete
		&& node->domain.num_unset > 0
		&& node->domain.remaining_entropy >= g_depth_min_entropy[b]);
}

/*
** Runs the first method, in precedence order, that is due on at least one
** line it can work on, and reports whether one ran. The search branches
** only once no method is due anywhere.
*/
int	prune_strat_depth_bucket(t_solver_state *puzzle, int b)
{
	t_node_state		*node;
	t_line_sched		sched;
	t_prune_routine_cfg	cfg;
	unsigned int		lines;
	int					method;

	node = puzzle->cur_node;
	if (!is_prunable(node, b))
		return (0);
	compute_line_sched(node, &sched);
	sched.period = calc_period(puzzle, node, b);
	method = -1;
	while (++method < PRUNE_METHOD_COUNT)
	{
		build_cfg(puzzle, &cfg, method, b);
		lines = due_lines(node, &sched, method,
				method_lines(puzzle, &cfg, method, sched.open));
		if (lines == 0)
			continue ;
		checkpoint_lines(node, &sched, method, lines);
		run_pruning_routine(puzzle, &cfg, method, lines);
		return (1);
	}
	return (0);
}
