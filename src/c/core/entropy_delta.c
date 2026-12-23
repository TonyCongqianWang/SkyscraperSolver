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
	puzzle->tables.cell_entropy_cum[0] = 0;
	puzzle->tables.constr_entropy_cum[0] = 0;
	count = 1;
	while (count <= MAX_SIZE)
	{
		puzzle->tables.cell_entropy_cum[count]
			= puzzle->tables.cell_entropy_cum[count - 1]
			+ entropy_delta_cell(p, count, size);
		puzzle->tables.constr_entropy_cum[count]
			= puzzle->tables.constr_entropy_cum[count - 1]
			+ entropy_delta_constr(p, count, size);
		count++;
	}
}

/* The entropies of the empty grid. */
void	init_grid_entropy(t_node_state *node)
{
	const t_size_tables	*tables;
	int					line;

	tables = &node->solver->tables;
	node->domain.remaining_entropy = tables->max_entropy;
	line = -1;
	while (++line < 2 * node->size)
	{
		node->domain.cell_entropy[line]
			= node->size * tables->cell_entropy_cum[node->size];
		node->domain.digit_entropy[line]
			= node->size * tables->constr_entropy_cum[node->size];
	}
}
