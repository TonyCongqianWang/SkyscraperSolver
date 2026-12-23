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
#include "probe_schedule.h"
#include "math_utils.h"
#include "params_depth_arrays.h"
#include "params_config.h"

/*
** The period of a method at the node is its own coefficient of depth bucket
** b times ((max - rem) / rem)^0.75, the growth computed here. It rises as
** the entropy falls, so pruning runs rarer deeper in the tree.
*/
static double	period_growth(const t_solver_state *puzzle)
{
	int	rem;

	rem = puzzle->run.cur_node->domain.remaining_entropy;
	if (rem < 1)
		rem = 1;
	return (dpow075_approx((double)(puzzle->tables.max_entropy - rem) / rem));
}

/* Never negative: a run that pruned nothing must not be due again. */
static double	calc_period(double scale, double growth)
{
	if (scale < 0)
		return (0);
	return (scale * growth);
}

/*
** Visibility propagation, in two tiers (see cp_globally_due): once the global
** entropy dropped by the global period, on the lines whose entropy dropped by
** the line period. The global mark moves to the entropy right after a run
** that executed at least one line; with no line due it stays, so the next
** step checks the lines again.
*/
static int	dp_step(t_solver_state *puzzle, int b, double growth)
{
	const t_depth_tables	*t;
	t_node_state			*node;
	t_prune_routine_cfg		cfg;
	t_line_sched			sched;
	unsigned int			lines;

	node = puzzle->run.cur_node;
	init_prune_cfg(&cfg, node, PRUNE_CONSTR, b);
	t = depth_tables(puzzle);
	if (node->domain.remaining_entropy < cfg.min_entropy
		|| !cp_globally_due(node,
			calc_period(t->period_coef_scale[b], growth)))
		return (0);
	compute_line_sched(node, &sched);
	sched.period = calc_period(t->line_period_coef_scale[b], growth);
	lines = due_lines(node, &sched, constr_lines(puzzle, &cfg, sched.open));
	if (lines == 0)
		return (0);
	checkpoint_lines(node, &sched, lines);
	run_pruning_routine(puzzle, &cfg, PRUNE_CONSTR, lines);
	node->sched_marks.dp_global = node->domain.remaining_entropy;
	return (1);
}

/*
** Probes the values that are due (see due_values), with the period of
** PROBE_PERIOD_COEF_SCALE. The clocks restart before the run, so its own
** prunings count towards the next one: unlike propagation on an unchanged
** line, probing the same values again after a productive run can prune
** more. A run that pruned nothing is not due again.
*/
static int	probe_step(t_solver_state *puzzle, int b, double growth)
{
	const t_depth_tables	*t;
	t_node_state			*node;
	t_prune_routine_cfg		cfg;
	unsigned int			values;

	node = puzzle->run.cur_node;
	init_prune_cfg(&cfg, node, PRUNE_PROBE, b);
	if (node->domain.remaining_entropy < cfg.min_entropy)
		return (0);
	t = depth_tables(puzzle);
	values = due_values(node,
			calc_period(t->probe_period_coef_scale[b], growth));
	if (values == 0)
		return (0);
	mark_values(node, values);
	run_pruning_routine(puzzle, &cfg, PRUNE_PROBE, values);
	return (1);
}

/*
** One pruning step in depth bucket b: visibility propagation where it is
** due, otherwise value probing where it is due. Reports whether a method
** ran; the search branches only once neither is due.
*/
int	prune_strat_depth_bucket(t_solver_state *puzzle, int b)
{
	const t_node_state	*node;
	double				growth;

	node = puzzle->run.cur_node;
	if (node->domain.is_invalid || node->domain.is_complete
		|| node->domain.num_unset == 0)
		return (0);
	growth = period_growth(puzzle);
	if (dp_step(puzzle, b, growth))
		return (1);
	return (probe_step(puzzle, b, growth));
}
