/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_effective_depth.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/30 17:35:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/30 17:35:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"
#include "params_depth_arrays.h"

double	get_num_set_warp(int size, int idx)
{
	const t_solver_params	*p;

	p = solver_params();
	if (size <= 7 && idx == 0)
		return (p->num_set_warp_0_le7);
	if (size <= 7 && idx == 1)
		return (p->num_set_warp_1_le7);
	if (size <= 7)
		return (p->num_set_warp_2_le7);
	if (size == 8 && idx == 0)
		return (p->num_set_warp_0_s8);
	if (size == 8 && idx == 1)
		return (p->num_set_warp_1_s8);
	if (size == 8)
		return (p->num_set_warp_2_s8);
	if (idx == 0)
		return (p->num_set_warp_0_s9);
	if (idx == 1)
		return (p->num_set_warp_1_s9);
	return (p->num_set_warp_2_s9);
}

static double	warp_progress(double u, double w0, double w1, double w2)
{
	if (u <= 0.25)
		return (4.0 * u * w0);
	if (u <= 0.50)
		return (w0 + 4.0 * (u - 0.25) * (w1 - w0));
	if (u <= 0.75)
		return (w1 + 4.0 * (u - 0.50) * (w2 - w1));
	return (w2 + 4.0 * (u - 0.75) * (1.0 - w2));
}

static int	solver_assigned_cells(int area, int num_unset, int given_count)
{
	return (area - num_unset - given_count);
}

int	effective_depth_bucket(const t_solver_state *puzzle)
{
	const t_node_state	*node;
	int					assigned;

	node = puzzle->run.cur_node;
	assigned = solver_assigned_cells(puzzle->run.squared_size,
			node->domain.num_unset, puzzle->run.given_count);
	return (node->tree.depth * DEPTH_STRIDE + assigned);
}

double	effective_depth(int size, int depth, int num_unset, int given_count)
{
	const t_solver_params	*p;
	double					d;
	double					s;
	double					alpha;
	int						area;

	p = solver_params();
	area = size * size;
	d = warp_progress((double)depth / area,
			get_depth_warp(size, 0), get_depth_warp(size, 1),
			get_depth_warp(size, 2));
	s = warp_progress((double)solver_assigned_cells(area, num_unset,
				given_count) / area,
			get_num_set_warp(size, 0), get_num_set_warp(size, 1),
			get_num_set_warp(size, 2));
	alpha = p->effective_depth_c0 + p->effective_depth_cd * d
		+ p->effective_depth_cs * s + p->effective_depth_cdd * d * d
		+ p->effective_depth_cds * d * s + p->effective_depth_css * s * s;
	return ((1.0 - alpha) * d + alpha * s);
}
