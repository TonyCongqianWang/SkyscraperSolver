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
#include "prune_method_lines.h"
#include "pruning_schedule.h"
#include "pruning_routines.h"
#include "pruning_configs.h"
#include "entropy.h"
#include "math_utils.h"
#include "params_depth_arrays.h"

static double	calc_period(t_solver_state *puzzle, t_node_state *node, int b)
{
	const t_depth_tables	*t;
	double					raw;
	int						rem;

	t = depth_tables();
	rem = node->domain.remaining_entropy;
	if (rem < 1)
		rem = 1;
	raw = (double)(puzzle->run.max_entropy - rem) / rem;
	return (t->period_coef_scale[b] * dpow075_approx(raw)
		+ t->period_coef_unset[b]
		* (puzzle->run.squared_size - node->domain.num_unset));
}

/*
** A lookahead method cannot run without a probe depth at this nesting,
** which also rules it out at the maximum nesting.
*/
static int	can_run(int method, int nesting)
{
	t_probe_depth	depth;

	if (method == PRUNE_CONSTR)
		return (1);
	depth = get_probe_depth(method, nesting);
	return (depth.positive > 0 || depth.negative > 0);
}

/*
** Nothing can run below the lowest threshold of the methods that can run
** at all, so most deep nodes skip the line schedule altogether.
*/
static int	is_prunable(const t_node_state *node, int b)
{
	int	method;

	if (node->domain.is_invalid || node->domain.is_complete
		|| node->domain.num_unset == 0)
		return (0);
	method = -1;
	while (++method < PRUNE_METHOD_COUNT)
	{
		if (node->domain.remaining_entropy
			>= depth_tables()->prune_min_entropy[method][b]
			&& can_run(method, node->tree.lookahead_depth))
			return (1);
	}
	return (0);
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

	node = puzzle->run.cur_node;
	if (!is_prunable(node, b))
		return (0);
	compute_line_sched(node, &sched);
	sched.period = calc_period(puzzle, node, b);
	method = -1;
	while (++method < PRUNE_METHOD_COUNT)
	{
		init_prune_cfg(&cfg, method, node->tree.lookahead_depth, b);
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
