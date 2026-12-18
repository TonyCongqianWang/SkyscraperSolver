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
** Visibility propagation's line schedule for one pruning step: per line its
** entropy, the open lines, the global entropy, the weights of the global
** and the line term (CP_CLOCK_LINE_SHARE), the period of the node and the
** largest share of a line's weighted entropy at its last run that the
** period may ask for (CP_PERIOD_MAX_SHARE).
*/
typedef struct s_line_sched
{
	int				entropy[MAX_N_CONSTR_PAIRS];
	unsigned int	open;
	int				total;
	double			total_weight;
	double			line_weight;
	double			period;
	double			max_share;
}	t_line_sched;

void			compute_line_sched(const t_node_state *node,
					t_line_sched *sched);
unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates);
void			checkpoint_lines(t_node_state *node,
					const t_line_sched *sched, unsigned int lines);
int				line_entropy(const t_node_state *node, int line);
int				line_max_entropy(const t_node_state *node);
void			mark_line_run(t_node_state *node, int line, int changed);

#endif
