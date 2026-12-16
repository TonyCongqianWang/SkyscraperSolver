/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop_init.c                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_drop.h"
#include "bit_ops.h"
#include "params_math.h"
#include "params_config.h"
#include "work_instrumentation.h"

static void	init_lines(t_node_state *node, t_drop_terms *dt)
{
	const int	*lc;
	int			line;
	int			v;
	int			c;

	lc = node->solver->run.constr_entropy_cum;
	line = -1;
	while (++line < 2 * node->size)
	{
		v = 0;
		while (++v <= node->size)
		{
			c = bit_count(node->domain.constrs.positions[line][v - 1]);
			dt->dl[line][v] = 0;
			dt->coll[line][v] = 0;
			dt->peers[line][v] = 0;
			if (c >= 1)
				dt->dl[line][v] = lc[c] - lc[c - 1];
			if (c >= 1)
				dt->coll[line][v] = lc[c] - lc[1];
		}
	}
}

/* Adds cell's drops to its lines' peer sums and its own others sum. */
static void	add_cell(t_node_state *node, t_drop_terms *dt, int cell)
{
	const int	*cc;
	int			bmp;
	int			col;
	int			row;
	int			v;

	cc = node->solver->run.cell_entropy_cum;
	bmp = node->domain.valid_val_bmps[cell];
	col = cell % node->size;
	row = node->size + cell / node->size;
	dt->others[cell] = 0;
	v = 0;
	while (++v <= node->size)
	{
		if (!(bmp & (1 << (v - 1))))
			continue ;
		dt->peers[col][v] += cc[bit_count(bmp)] - cc[bit_count(bmp) - 1]
			+ dt->dl[row][v];
		dt->peers[row][v] += cc[bit_count(bmp)] - cc[bit_count(bmp) - 1]
			+ dt->dl[col][v];
		dt->others[cell] += dt->dl[col][v] + dt->dl[row][v];
	}
}

static void	read_weights(const t_solver_params *p, int size, t_drop_terms *dt)
{
	dt->w_pos = get_sel_drop_pos_weight(p, size);
	dt->w_neg = get_sel_drop_neg_weight(p, size);
	dt->w_prod = get_sel_drop_prod_weight(p, size);
	dt->w_value = get_sel_tie_value_weight(p, size);
	dt->window = get_sel_drop_tie_window(p, size);
	dt->same_value = (get_sel_tie_same_value(p, size) > 0.5);
	dt->direct = (dt->window > 0.0);
	dt->has_drop = (dt->w_pos != 0.0 || dt->w_neg != 0.0
			|| dt->w_prod != 0.0);
}

/*
** Builds the sums once per rescore; returns 0, scanning nothing, when all
** weights are 0 or there is no entropy to normalize by.
*/
int	init_drop_terms(t_node_state *node, t_drop_terms *dt)
{
	const t_solver_params	*p;
	int						cell;

	p = solver_params(node->solver);
	read_weights(p, node->size, dt);
	dt->norm = (double)node->solver->run.max_entropy;
	if ((!dt->has_drop && (dt->w_value == 0.0 || !dt->direct))
		|| dt->norm <= 0.0)
		return (0);
	if (dt->direct)
		return (1);
	init_lines(node, dt);
	cell = -1;
	while (++cell < node->size * node->size)
		if (node->domain.valid_val_bmps[cell])
			add_cell(node, dt, cell);
	work_add(&node->solver->work, WORK_DOMAIN_SCAN,
		node->size * node->size);
	return (1);
}
