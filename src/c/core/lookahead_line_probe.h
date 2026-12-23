/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   lookahead_line_probe.h                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 23:02:06 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LOOKAHEAD_LINE_PROBE_H
# define LOOKAHEAD_LINE_PROBE_H

# include "lookahead_dive.h"

/*
** A one-assignment positive probe whose assignment creates no Latin single
** and no contradiction can only fail the clue check of the cell's column and
** row. Such a probe is decided on line copies of the two lines instead of a
** probe node, with the same outcome, marks and counters (see
** lookahead_line_probe.c).
*/
int				line_probe_applies(const t_solver_state *puzzle,
					t_node_transition next, int depth);
t_probe_result	line_probe(t_solver_state *puzzle, t_node_transition next);

#endif
