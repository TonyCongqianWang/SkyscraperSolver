/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_verification.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "check_node_validity.h"
#include "tree_search.h"

/* Strong verification belongs only to bounded, first-order probe leaves. */
/*
** The main search checks every operation with its own check mode. Inside
** lookahead, only the leaf of a top-level probe that reached its depth or
** progress limit runs the probe's check mode; everything else only checks
** validity.
*/
t_check_mode	select_search_check_mode(const t_node_state *node,
				t_check_mode mode)
{
	t_leaf_state	leaf;

	if (!mode.run_constr)
		return (mode);
	if (node->tree.lookahead_depth == 0)
		return (node->search_policy.check);
	if (node->tree.lookahead_depth != 1)
		return (g_check_constr);
	leaf = classify_search_leaf(node);
	if (leaf != LEAF_DEPTH_LIMIT && leaf != LEAF_PROGRESS_LIMIT)
		return (g_check_constr);
	return (node->search_policy.check);
}
