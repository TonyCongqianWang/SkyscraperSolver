/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_strat_select.h                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 20:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 20:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNE_STRAT_SELECT_H
# define PRUNE_STRAT_SELECT_H
# include "puzzle_structs.h"
# include "pruning_schedule.h"
# include "pruning_routines.h"

t_level_query	select_pruning_method(t_solver_state *puzzle,
					const t_line_sched *s, t_prune_routine_cfg *cfg,
					unsigned int *lines);

#endif
