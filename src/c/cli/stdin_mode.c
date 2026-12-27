/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   stdin_mode.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/31 00:38:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "stdin_mode.h"
#include "stdin_tokenize.h"
#include "stdin_read.h"
#include "print_io.h"
#include "buffered_write.h"
#include "puzzle_structs.h"
#include "puzzle_solver.h"
#include "puzzle_init.h"
#include "solution_storage.h"
#include "solution_storage_owned.h"
#include "argument_parsing.h"
#include "cli_instance_config.h"

#include <string.h>
#include <stdio.h>

/*
** Announces the next puzzle before anything can go wrong with it. Invalid lines
** count too, so that puzzle n always belongs to the nth end marker.
** Returns 0 if the output could not be written.
*/
static int	start_instance(void)
{
	(*error_instance())++;
	fputs("--- INSTANCE ", stdout);
	put_number(write_buffered, *error_instance());
	print_message(write_buffered, " ---");
	return (flush_buffered());
}

/*
** Sets failed if there is no result for this puzzle.
** Returns 0 if the output could not be written.
*/
static int	process_stdin_instance(t_solver_state *puzzle, int argc,
		char **argv, int *failed)
{
	if (!start_instance())
		return (0);
	reset_instance_state(puzzle);
	work_reset(&puzzle->work);
	cli_configure_instance(puzzle);
	if (argc == -1)
		print_error("A closing quote is missing.");
	if (argc == -2)
		print_error("The line is too long or has a NUL byte.");
	if (argc < 0 || init_puzzle_from_argv(puzzle, argc, argv) != 0)
		*failed = 1;
	else
	{
		solve_puzzle(puzzle);
		print_solver_result(write_buffered, puzzle);
		if (puzzle->run.is_out_of_memory)
			*failed = 1;
	}
	print_message(write_buffered, "--- END_OF_INSTANCE ---");
	free_solution_storage(puzzle);
	return (flush_buffered());
}

/*
** Returns the number of arguments, -1 if a closing quote is missing, or -2 if
** the line is invalid. The program name is left out, as nothing reads it.
*/
static int	build_fake_argv(char **fake_argv, char *max_solutions,
		char *line, t_line status)
{
	int	fake_argc;
	int	tokens;

	memset(fake_argv, 0, (MAX_CLI_ARGS + 1) * sizeof(*fake_argv));
	if (status == LINE_INVALID)
		return (-2);
	fake_argc = 1;
	if (max_solutions)
	{
		fake_argv[fake_argc++] = "-s";
		fake_argv[fake_argc++] = max_solutions;
	}
	tokens = tokenize_line(line, &fake_argv[fake_argc],
			(MAX_CLI_ARGS + 1) - fake_argc);
	if (tokens < 0)
		return (-1);
	return (fake_argc + tokens);
}

/* Returns whether the end of the input was reached. */
static int	is_input_read(void)
{
	*error_instance() = 0;
	if (ferror(stdin))
		print_error("The input could not be read.");
	return (!ferror(stdin));
}

/* Solves every line, and returns 1 if any of them failed. */
int	run_stdin_mode(char *max_solutions)
{
	static t_solver_state	puzzle;
	char					line[4096];
	char					*fake_argv[MAX_CLI_ARGS + 1];
	t_line					status;
	int						failed;

	failed = 0;
	status = read_line(line, sizeof(line));
	while (status != LINE_END)
	{
		if (status != LINE_BLANK && !process_stdin_instance(&puzzle,
				build_fake_argv(fake_argv, max_solutions, line, status),
				fake_argv, &failed))
		{
			print_error(WRITE_ERROR);
			return (1);
		}
		status = read_line(line, sizeof(line));
	}
	return (!is_input_read() || failed);
}
