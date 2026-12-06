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
** Probe depths {positive, negative} per nesting level for the two lookahead
** methods, D1 and D3. D1 probes one assignment deep on both sides; D3 is
** disabled.
*/
const t_probe_depth	g_probe_depths[MAX_LOOKAHEAD_DEPTH][LOOKAHEAD_METHOD_COUNT]
	= {
{{1, 1}, {0, 0}},
{{1, 1}, {0, 0}},
{{1, 1}, {0, 0}}
};
