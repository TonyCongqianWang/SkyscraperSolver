/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   restarts.c                                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "restarts.h"
#include "kept_path.h"
#include "lookahead.h"
#include "search_steps.h"

void	start_attempt(t_solver_state *puzzle)
{
	puzzle->run.attempt_start = puzzle->run.nodes_visited;
	puzzle->run.returned_to = puzzle->tables.restart_levels;
}

void	init_restarts(t_solver_state *puzzle)
{
	puzzle->run.restarts = 0;
	puzzle->run.kept_length = 0;
	puzzle->run.is_probing = 0;
	return_to(puzzle, 0);
	puzzle->run.attempt_nodes = puzzle->tables.restart_nodes;
	start_attempt(puzzle);
}

void	restart(t_solver_state *puzzle)
{
	keep_path(puzzle);
	return_to(puzzle, 0);
	puzzle->run.restarts++;
	puzzle->run.attempt_nodes *= 2;
	start_attempt(puzzle);
	start_lookahead(puzzle);
}
