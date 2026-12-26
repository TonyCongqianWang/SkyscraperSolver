/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   main.c                                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "print_io.h"
#include "direct_write.h"
#include "buffered_write.h"
#include "puzzle_structs.h"
#include "puzzle_solver.h"
#include "solution_storage.h"
#include "solution_storage_owned.h"
#include "argument_parsing.h"
#include "stdin_mode.h"
#include "stdin_options.h"
#include "cli_instance_config.h"

static int	run_single_puzzle(int argc, char **argv)
{
	static t_solver_state	puzzle;
	int						parsing_retcode;

	work_reset(&puzzle.work);
	cli_configure_instance(&puzzle);
	parsing_retcode = init_puzzle_from_argv(&puzzle, argc, argv);
	if (parsing_retcode != 0)
	{
		free_solution_storage(&puzzle);
		return (parsing_retcode);
	}
	solve_puzzle(&puzzle);
	print_solver_result(write_directly, &puzzle);
	free_solution_storage(&puzzle);
	if (direct_write_failed() || !flush_buffered())
	{
		print_error(WRITE_ERROR);
		return (1);
	}
	return (puzzle.run.is_out_of_memory);
}

int	main(int argc, char **argv)
{
	char	*max_solutions;

	if (has_stdin_flag(argc, argv))
	{
		if (!find_max_solutions_arg(argc, argv, &max_solutions))
			return (-1);
		return (run_stdin_mode(max_solutions));
	}
	return (run_single_puzzle(argc, argv));
}
