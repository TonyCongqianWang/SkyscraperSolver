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
** Visibility propagation's line filter for one pruning step: per line its
** schedule entropy, the open lines, the global-entropy value of one unit of
** line entropy, and the line period of the node.
*/
typedef struct s_line_sched
{
	int				entropy[MAX_N_CONSTR_PAIRS];
	unsigned int	open;
	double			line_unit;
	double			period;
}	t_line_sched;

int				cp_globally_due(const t_node_state *node, double period);
void			compute_line_sched(const t_node_state *node,
					t_line_sched *sched);
unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates);
void			checkpoint_lines(t_node_state *node,
					const t_line_sched *sched, unsigned int lines);
int				line_entropy(const t_node_state *node, int line);
int				line_max_entropy(const t_node_state *node);
int				sched_line_entropy(const t_node_state *node, int line);
int				sched_line_max_entropy(const t_node_state *node);
void			mark_line_run(t_node_state *node, int line, int changed);

#endif
