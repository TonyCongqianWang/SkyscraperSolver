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

void	init_restarts(t_solver_state *puzzle)
{
	puzzle->run.restarts = 0;
	puzzle->run.kept_length = 0;
	puzzle->run.is_probing = 0;
	return_to(puzzle, 0);
	puzzle->run.dead_ends = 0;
	puzzle->run.attempt_length = puzzle->tables.restart_dead_ends;
	puzzle->run.attempt_end = puzzle->run.attempt_length;
}

void	restart(t_solver_state *puzzle)
{
	keep_path(puzzle);
	return_to(puzzle, 0);
	puzzle->run.restarts++;
	puzzle->run.attempt_length *= RESTART_GROWTH;
	puzzle->run.attempt_end = puzzle->run.dead_ends
		+ puzzle->run.attempt_length;
	start_lookahead(puzzle);
}
