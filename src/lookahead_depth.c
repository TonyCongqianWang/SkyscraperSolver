/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   lookahead_depth.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/26 11:52:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 11:52:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "lookahead_depth.h"

/*
** Probe depths per nesting level and pruning method: visibility
** propagation never probes, D1 probes one assignment deep on both sides
** and D3 is disabled.
*/
const t_probe_depth	g_probe_depths[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
{{0, 0}, {1, 1}, {0, 0}},
{{0, 0}, {1, 1}, {0, 0}},
{{0, 0}, {1, 1}, {0, 0}}
};
