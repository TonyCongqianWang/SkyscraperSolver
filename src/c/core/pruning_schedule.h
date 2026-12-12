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

# define PRIORITY_LEVELS 3

/*
** Scheduling state of one pruning step: per line its entropy and level-0
** potential, the open lines, the global entropy, the depth bucket and its
** period, and per priority level the weights of the global and the line
** entropy drop (line weights include the 2N factor of the potential).
*/
typedef struct s_line_sched
{
	int				potential[MAX_N_CONSTR_PAIRS];
	int				entropy[MAX_N_CONSTR_PAIRS];
	unsigned int	open;
	int				total;
	int				bucket;
	double			period;
	double			total_weight[PRIORITY_LEVELS];
	double			line_weight[PRIORITY_LEVELS];
}	t_line_sched;

/* Method `method` waiting on `line` at priority `level` (0 .. 2). */
typedef struct s_level_query
{
	int	method;
	int	line;
	int	level;
}	t_level_query;

void			compute_line_sched(const t_node_state *node,
					t_line_sched *sched);
unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					int method, unsigned int candidates);
unsigned int	level_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates, t_level_query q);
void			checkpoint_lines(t_node_state *node,
					const t_line_sched *sched, int method,
					unsigned int lines);
int				line_entropy(const t_node_state *node, int line);
int				entropy_potential(const t_node_state *node, int entropy);
int				line_potential(const t_node_state *node, int line);
void			mark_line_run(t_node_state *node, int method, int line);

#endif
