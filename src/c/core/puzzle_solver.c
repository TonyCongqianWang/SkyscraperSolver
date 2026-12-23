/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_solver.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:29:27 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_solver.h"
#include "search_timeout.h"
#include "tree_search.h"
#include "search_context.h"
#include "root_domain.h"
#include "check_node_validity.h"

int	solve_puzzle(t_solver_state *puzzle, int max_depth)
{
	search_timeout_init(&puzzle->timeout, &puzzle->work, &puzzle->work_model);
	if (search_timeout_failed(&puzzle->timeout))
		return (0);
	init_root_domain(puzzle);
	if (puzzle->run.cur_node->domain.is_complete)
		check_node_validity(puzzle);
	if (puzzle->run.cur_node->domain.is_invalid)
		return (0);
	if (max_depth >= 0)
		set_search_bounds(puzzle->run.cur_node, max_depth,
			puzzle->run.squared_size - max_depth);
	tree_search(puzzle);
	return (puzzle->run.solutions_found);
}
