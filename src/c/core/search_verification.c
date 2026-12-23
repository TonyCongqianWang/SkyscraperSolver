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

/*
** The main search checks every operation with its own check mode; inside
** lookahead every operation only checks the clues of its lines.
*/
t_check_mode	select_search_check_mode(const t_node_state *node)
{
	if (node->tree.lookahead_depth == 0)
		return (node->search_policy.check);
	return (g_check_constr);
}
