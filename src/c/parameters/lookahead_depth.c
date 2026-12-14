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
** Probe depths {positive, negative} of the lookahead per nesting level: one
** assignment deep, positive probes only. Negative probes cost little but
** hardly shrink the main tree.
*/
const t_probe_depth	g_probe_depths[MAX_LOOKAHEAD_DEPTH] = {
{1, 0},
{1, 0},
{1, 0}
};
