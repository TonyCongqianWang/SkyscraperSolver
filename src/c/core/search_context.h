/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_context.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_CONTEXT_H
# define SEARCH_CONTEXT_H
# include "puzzle_structs.h"

void	init_root_search_policy(t_node_state *node);
void	apply_search_transition(t_solver_state *puzzle, t_node_transition next,
			int is_neg);
void	enter_search_child(t_solver_state *puzzle, t_node_transition next,
			t_sol_count solutions_found);
void	leave_search_child(t_solver_state *puzzle);
void	set_search_bounds(t_node_state *node, int max_depth, int target);

#endif
