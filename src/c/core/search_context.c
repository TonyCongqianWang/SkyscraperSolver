/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_context.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_context.h"

void	set_search_bounds(t_node_state *node, int max_depth, int target)
{
	node->search_policy.limits.max_depth = max_depth;
	node->search_policy.limits.target_nunset = target;
}

void	init_root_search_policy(t_node_state *node)
{
	node->search_policy.check = g_check_constr;
	node->search_policy.cache_refresh = CACHE_REFRESH_STALE;
	node->search_policy.limits.max_solutions = node->solver->run.max_solutions;
	set_search_bounds(node, node->size * node->size, 0);
}
