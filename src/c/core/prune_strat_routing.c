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

void	set_main_search_check_mode(t_node_state *node, int bucket)
{
	if (node->tree.lookahead_depth == 0)
		node->search_policy.check = main_check_mode(node->solver, bucket);
}

int	prune_current_step(t_solver_state *puzzle)
{
	int	bucket;

	bucket = effective_depth_bucket(puzzle);
	set_main_search_check_mode(puzzle->run.cur_node, bucket);
	return (prune_strat_depth_bucket(puzzle, bucket));
}
