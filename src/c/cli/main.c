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
#include "puzzle_structs.h"
#include "puzzle_solver.h"
#include "solution_storage.h"
#include "solution_storage_owned.h"
#include "argument_parsing.h"
#include "stdin_mode.h"
#include "stdin_tokenize.h"
#include "search_timeout_cli.h"
#include "cli_instance_config.h"

#ifdef WORK_TIMEOUT
# include "search_timeout_work.h"
# include <stdio.h>
# include <string.h>

/* The WORK_TIMEOUT build reports its compiled work model's hash. */
static int	work_model_query(int argc, char **argv)
{
	if (argc != 2 || strcmp(argv[1], "--work-model-sha256"))
		return (0);
	puts(search_timeout_work_model_sha256());
	return (1);
}
#else

static int	work_model_query(int argc, char **argv)
{
	(void)argc;
	(void)argv;
	return (0);
}
#endif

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
	search_timeout_apply_cli(&puzzle.timeout);
	solve_puzzle(&puzzle, -1);
	print_solver_result(&puzzle);
	free_solution_storage(&puzzle);
	return (0);
}

int	main(int argc, char **argv)
{
	t_cli_env	env;

	if (work_model_query(argc, argv))
		return (0);
	cli_env_read(&env);
	if (!search_timeout_configure_cli(&env))
	{
		print_error("Invalid search timeout configuration or clock failure");
		return (1);
	}
	if (has_stdin_flag(argc, argv))
		return (run_stdin_mode(argc, argv));
	return (run_single_puzzle(argc, argv));
}
