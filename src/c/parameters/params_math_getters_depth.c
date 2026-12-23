/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math_getters_depth.c                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

double	get_depth_warp(const t_solver_params *p, int size, int idx)
{
	if (size <= 7 && idx == 0)
		return (p->depth_warp_0_le7);
	if (size <= 7 && idx == 1)
		return (p->depth_warp_1_le7);
	if (size <= 7)
		return (p->depth_warp_2_le7);
	if (size == 8 && idx == 0)
		return (p->depth_warp_0_s8);
	if (size == 8 && idx == 1)
		return (p->depth_warp_1_s8);
	if (size == 8)
		return (p->depth_warp_2_s8);
	if (idx == 0)
		return (p->depth_warp_0_s9);
	if (idx == 1)
		return (p->depth_warp_1_s9);
	return (p->depth_warp_2_s9);
}
