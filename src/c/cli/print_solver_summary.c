/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_solver_summary.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/24 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/24 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "print_io.h"
#include "print_grid.h"
#include "print_work.h"
#include "search_timeout.h"
#include "search_timeout_cli.h"
#include <stdio.h>
#include <stdlib.h>

/*
** Shared summary contract for standalone and --stdin execution modes.
** Stdin mode adds only a delimiter after the complete result.
*/
static void	print_solver_summary(t_solver_state *puzzle)
{
	print_value("Max solutions", puzzle->run.max_solutions);
	print_value("Solutions found", puzzle->run.solutions_found);
	print_value("Nodes visited", puzzle->run.nodes_visited);
	print_value("Main nodes visited", puzzle->run.main_nodes_visited);
	print_value("Pruning runs", puzzle->run.prune_runs_count);
	print_value("Lookahead runs", puzzle->run.lookahead_runs_count);
	print_value("Lookahead probes", puzzle->run.lookahead_probes_count);
	print_value("Lookahead failed probes",
		puzzle->run.lookahead_failed_probes_count);
	search_timeout_report(&puzzle->timeout);
	print_work_counters(&puzzle->work, puzzle->run.solutions_found,
		puzzle->run.nodes_visited);
	fflush(stdout);
}

/*
** Shared per-puzzle result: same summary, work counters and solution grids.
*/
void	print_solver_result(t_solver_state *puzzle)
{
	t_sol_count	solution_idx;
	int			append_nl;

	if (puzzle->run.search_failed)
		exit(EXIT_FAILURE);
	if (search_timeout_failed(&puzzle->timeout))
		search_timeout_report(&puzzle->timeout);
	print_solver_summary(puzzle);
	if (!puzzle->run.solutions)
		return ;
	solution_idx = 0;
	while (solution_idx < puzzle->run.solutions_found
		&& (solution_idx < puzzle->run.max_solutions || solution_idx == 0))
	{
		append_nl = solution_idx < puzzle->run.solutions_found - 1;
		append_nl &= solution_idx < puzzle->run.max_solutions - 1;
		puzzle->run.cur_node = puzzle->run.solutions + solution_idx;
		print_solution_grid(puzzle, append_nl);
		solution_idx++;
	}
}
