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
#include "prune_lookahead.h"
#include "value_lookahead.h"
#include "solution_storage.h"
#include "math_utils.h"
#include "params_depth_arrays.h"

/*
** Period of a method at the node: scale * ((max - rem) / rem)^0.75 plus
** unset * set cells, with the method's own coefficients of depth bucket b.
** It grows as the entropy falls, so pruning runs rarer deeper in the tree.
** It is never negative: a run that pruned nothing must not be due again.
*/
static double	calc_period(const t_solver_state *puzzle,
					const t_node_state *node, double scale, double unset)
{
	double	raw;
	double	period;
	int		rem;

	rem = node->domain.remaining_entropy;
	if (rem < 1)
		rem = 1;
	raw = (double)(puzzle->run.max_entropy - rem) / rem;
	period = scale * dpow075_approx(raw)
		+ unset * (puzzle->run.squared_size - node->domain.num_unset);
	if (period < 0)
		return (0);
	return (period);
}

/*
** Visibility propagation on the lines where it is due (see due_lines), with
** the period of PERIOD_COEF_SCALE and PERIOD_COEF_UNSET.
*/
static int	dp_step(t_solver_state *puzzle, int b)
{
	const t_depth_tables	*t;
	t_node_state			*node;
	t_prune_routine_cfg		cfg;
	t_line_sched			sched;
	unsigned int			lines;

	node = puzzle->run.cur_node;
	init_prune_cfg(&cfg, node, PRUNE_CONSTR, b);
	if (node->domain.remaining_entropy < cfg.min_entropy)
		return (0);
	t = depth_tables(puzzle);
	compute_line_sched(node, &sched);
	sched.period = calc_period(puzzle, node, t->period_coef_scale[b],
			t->period_coef_unset[b]);
	lines = due_lines(node, &sched, constr_lines(puzzle, &cfg, sched.open));
	if (lines == 0)
		return (0);
	checkpoint_lines(node, &sched, lines);
	run_pruning_routine(puzzle, &cfg, PRUNE_CONSTR, lines);
	return (1);
}

/*
** Lookahead on the values where it is due (see due_values), with the period
** of LA_PERIOD_COEF_SCALE and LA_PERIOD_COEF_UNSET. The clocks restart
** before the run, so its own prunings count towards the next one: unlike
** propagation on an unchanged line, probing the same values again after a
** productive run can prune more. A run that pruned nothing is not due again.
*/
static int	lookahead_step(t_solver_state *puzzle, int b)
{
	const t_depth_tables	*t;
	t_node_state			*node;
	t_prune_routine_cfg		cfg;
	unsigned int			values;

	node = puzzle->run.cur_node;
	init_prune_cfg(&cfg, node, PRUNE_D1, b);
	if (node->domain.remaining_entropy < cfg.min_entropy
		|| node->tree.lookahead_depth >= MAX_LOOKAHEAD_DEPTH
		|| get_enabled_passes(node, &cfg.lookahead) == LOOKAHEAD_NONE
		|| solution_limit_reached(puzzle))
		return (0);
	t = depth_tables(puzzle);
	values = due_values(node, calc_period(puzzle, node,
				t->la_period_coef_scale[b], t->la_period_coef_unset[b]));
	if (values == 0)
		return (0);
	mark_values(node, values);
	run_pruning_routine(puzzle, &cfg, PRUNE_D1, values);
	return (1);
}

/*
** One pruning step in depth bucket b: visibility propagation where it is
** due, otherwise the lookahead where it is due. Reports whether a method
** ran; the search branches only once neither is due.
*/
int	prune_strat_depth_bucket(t_solver_state *puzzle, int b)
{
	const t_node_state	*node;

	node = puzzle->run.cur_node;
	if (node->domain.is_invalid || node->domain.is_complete
		|| node->domain.num_unset == 0)
		return (0);
	if (dp_step(puzzle, b))
		return (1);
	return (lookahead_step(puzzle, b));
}
