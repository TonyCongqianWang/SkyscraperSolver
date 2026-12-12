/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   entropy_delta.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/20 18:20:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/20 18:20:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "entropy.h"
#include "bit_ops.h"
#include "work_instrumentation.h"
#include "params_config.h"

int	entropy_delta_cell(const t_solver_params *p, int old_count, int size)
{
	return ((get_log2_scaled(old_count) - get_log2_scaled(old_count - 1))
		* get_weight_cell(p, size) / ENTROPY_SCALE);
}

int	entropy_delta_constr(const t_solver_params *p, int old_count, int size)
{
	return ((get_log2_scaled(old_count) - get_log2_scaled(old_count - 1))
		* get_weight_constr(p, size) / ENTROPY_SCALE);
}

/*
** Entropy of a cell or line digit with count candidates, as the sum of the
** rounded per-removal deltas, so that removing several candidates at once
** charges exactly what removing them one by one did.
*/
void	init_entropy_deltas(t_solver_state *puzzle, int size)
{
	const t_solver_params	*p;
	int						count;

	p = solver_params(puzzle);
	puzzle->run.cell_entropy_cum[0] = 0;
	puzzle->run.constr_entropy_cum[0] = 0;
	count = 1;
	while (count <= MAX_SIZE)
	{
		puzzle->run.cell_entropy_cum[count]
			= puzzle->run.cell_entropy_cum[count - 1]
			+ entropy_delta_cell(p, count, size);
		puzzle->run.constr_entropy_cum[count]
			= puzzle->run.constr_entropy_cum[count - 1]
			+ entropy_delta_constr(p, count, size);
		count++;
	}
}

int	compute_constr_entropy(t_node_state *node, int idx, int size)
{
	const t_solver_params	*p;
	int						entropy;
	int						v;
	int						pos_count;

	p = solver_params(node->solver);
	entropy = 0;
	v = 0;
	while (v < size)
	{
		pos_count = bit_count(node->domain.constrs.positions[idx][v]);
		entropy += get_log2_scaled(pos_count)
			* get_weight_constr(p, size) / ENTROPY_SCALE;
		v++;
	}
	return (entropy);
}

double	get_relative_constr_entropy(t_node_state *node, int idx, int size)
{
	int	current_entropy;

	work_add(&node->solver->work, WORK_REL_ENTROPY_VALUE, size);
	current_entropy = compute_constr_entropy(node, idx, size);
	if (node->solver->run.constr_max_entropy <= 0)
		return (0.0);
	return ((double)current_entropy / node->solver->run.constr_max_entropy);
}
