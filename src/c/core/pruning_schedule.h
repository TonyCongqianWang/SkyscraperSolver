/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_schedule.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNING_SCHEDULE_H
# define PRUNING_SCHEDULE_H

# include "puzzle_structs.h"

/*
** Visibility propagation's line schedule for one pruning step: the open
** lines, the global entropy, and the period of the node.
*/
typedef struct s_line_sched
{
	unsigned int	open;
	int				total;
	double			period;
}	t_line_sched;

void			compute_line_sched(const t_node_state *node,
					t_line_sched *sched);
unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates);
void			checkpoint_lines(t_node_state *node,
					const t_line_sched *sched, unsigned int lines);
int				line_entropy(const t_node_state *node, int line);
void			mark_line_run(t_node_state *node, int line);

#endif
