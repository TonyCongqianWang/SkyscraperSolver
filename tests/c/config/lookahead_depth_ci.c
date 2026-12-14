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
** CI probe depths {positive, negative}: every nesting level probes on both
** sides, at most two assignments deep. Levels 0 and 1 run depth-2 probes, so
** nested lookahead runs inside them; each level has its own pair, so the
** depth matrix check catches a mixed-up level.
*/
const t_probe_depth	g_probe_depths[MAX_LOOKAHEAD_DEPTH] = {
{2, 2},
{2, 1},
{1, 1}
};
