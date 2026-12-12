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
#include "prune_strat_select.h"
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

	t = depth_tables(puzzle);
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
** at all, so most deep nodes skip the line schedule altogether. Otherwise
** the step's line schedule and period are prepared.
*/
static int	prepare_step(t_solver_state *puzzle, t_line_sched *sched, int b)
{
	t_node_state	*node;
	int				method;

	node = puzzle->run.cur_node;
	if (node->domain.is_invalid || node->domain.is_complete
		|| node->domain.num_unset == 0)
		return (0);
	method = -1;
	while (++method < PRUNE_METHOD_COUNT)
	{
		if (node->domain.remaining_entropy
			>= depth_tables(node->solver)->prune_min_entropy[method][b]
			&& can_run(method, node->tree.lookahead_depth))
		{
			compute_line_sched(node, sched);
			sched->period = calc_period(puzzle, node, b);
			sched->bucket = b;
			return (1);
		}
	}
	return (0);
}

/*
** Runs the method with the highest priority level on any line it can work
** on, ties going to the precedence order, on its lines at that level, and
** reports whether one ran. The search branches only once no method is due
** anywhere.
*/
int	prune_strat_depth_bucket(t_solver_state *puzzle, int b)
{
	t_line_sched		sched;
	t_prune_routine_cfg	cfg[PRUNE_METHOD_COUNT];
	t_level_query		best;
	unsigned int		lines[PRUNE_METHOD_COUNT];

	if (!prepare_step(puzzle, &sched, b))
		return (0);
	best = select_pruning_method(puzzle, &sched, cfg, lines);
	if (best.level < 0)
		return (0);
	checkpoint_lines(puzzle->run.cur_node, &sched, best.method,
		lines[best.method]);
	run_pruning_routine(puzzle, &cfg[best.method], best.method,
		lines[best.method]);
	return (1);
}
