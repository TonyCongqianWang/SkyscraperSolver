/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_strat_routing.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "strategy_routing.h"
#include "prune_strat_bucket.h"
#include "params_depth_arrays.h"
#include "pruning_configs.h"

/*
** Main-search nodes check their operations with the main check mode of
** their depth bucket, from entering the node on.
*/
int	refresh_main_check(t_solver_state *puzzle)
{
	int	d;

	d = puzzle->cur_node->tree.depth * DEPTH_STRIDE
		+ puzzle->squared_size - puzzle->cur_node->domain.num_unset;
	if (puzzle->cur_node->tree.lookahead_depth == 0)
		puzzle->cur_node->search_policy.check = main_check_mode(d);
	return (d);
}

int	prune_current_step(t_solver_state *puzzle)
{
	return (prune_strat_depth_bucket(puzzle, refresh_main_check(puzzle)));
}
