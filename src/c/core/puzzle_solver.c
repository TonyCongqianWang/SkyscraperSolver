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
#include "propagation.h"
#include "root_domain.h"
#include "search_timeout.h"
#include "tree_search.h"

void	solve_puzzle(t_solver_state *puzzle)
{
	search_timeout_init(&puzzle->timeout, &puzzle->work, &puzzle->work_model);
	init_root_domain(puzzle);
	if (!propagate(puzzle))
		return ;
	puzzle->run.nodes_visited++;
	puzzle->run.restart_nodes = puzzle->tables.restart_nodes;
	tree_search(puzzle);
}
