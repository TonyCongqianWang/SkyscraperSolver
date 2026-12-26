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

/*
** Shared summary contract for standalone and --stdin execution modes.
** Stdin mode adds only a delimiter after the complete result.
*/
static void	print_solver_summary(t_write_text write_text,
				t_solver_state *puzzle)
{
	print_value(write_text, "Max solutions", puzzle->run.max_solutions);
	print_value(write_text, "Solutions found", puzzle->run.solutions_found);
	print_value(write_text, "Nodes visited", puzzle->run.nodes_visited);
	print_value(write_text, "Clue checks", puzzle->run.clue_checks);
	print_value(write_text, "Cells checked", puzzle->run.cells_checked);
	print_work_counters(&puzzle->work, puzzle->run.solutions_found,
		puzzle->run.nodes_visited);
}

/*
** Shared per-puzzle result: same summary, work counters and solution grids.
** Without a limit the domains of all solutions follow the last grid. A search
** that ran out of memory only prints an error, as its count is not final.
*/
void	print_solver_result(t_write_text write_text, t_solver_state *puzzle)
{
	t_sol_count	solution_idx;
	int			append_nl;

	if (puzzle->run.is_out_of_memory)
	{
		print_error("Not enough memory to store the solutions.");
		return ;
	}
	print_solver_summary(write_text, puzzle);
	if (!puzzle->run.solutions)
		return ;
	solution_idx = 0;
	while (solution_idx < puzzle->run.solutions_found
		&& (solution_idx < puzzle->run.max_solutions || solution_idx == 0))
	{
		append_nl = solution_idx < puzzle->run.solutions_found - 1;
		append_nl &= solution_idx + 1 < puzzle->run.max_solutions;
		print_solution_grid(write_text,
			puzzle->run.solutions + solution_idx, puzzle->run.size, append_nl);
		solution_idx++;
	}
	if (puzzle->run.max_solutions == 0 && puzzle->run.solutions_found > 0)
		print_solution_domains(write_text, puzzle);
}
