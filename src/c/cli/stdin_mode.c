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
	if (argc < 0)
		print_error("A closing quote is missing.");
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

/* Returns the number of arguments, or -1 if the line is invalid. */
static int	build_fake_argv(char **fake_argv, char *prog,
		char *max_solutions, char *line)
{
	int	fake_argc;
	int	tokens;

	memset(fake_argv, 0, (MAX_CLI_ARGS + 1) * sizeof(*fake_argv));
	fake_argc = 0;
	fake_argv[fake_argc++] = prog;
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

static int	read_and_strip_line(char *line, int size)
{
	size_t	len;

	if (!fgets(line, size, stdin))
	{
		*error_instance() = 0;
		if (ferror(stdin))
			print_error("The input could not be read.");
		return (0);
	}
	len = strlen(line);
	if (len > 0 && line[len - 1] == '\n')
		line[--len] = '\0';
	if (len > 0 && line[len - 1] == '\r')
		line[--len] = '\0';
	if (strspn(line, " \t") == len)
		return (-1);
	return (1);
}

/* Solves every line, and returns 1 if any of them failed. */
int	run_stdin_mode(int argc, char **argv)
{
	static t_solver_state	puzzle;
	char					line[4096];
	char					*fake_argv[MAX_CLI_ARGS + 1];
	int						ret;
	int						failed;

	failed = 0;
	while (1)
	{
		ret = read_and_strip_line(line, sizeof(line));
		if (ret == 0)
			break ;
		if (ret == -1)
			continue ;
		ret = build_fake_argv(fake_argv, argv[0],
				find_max_solutions_arg(argc, argv), line);
		if (!process_stdin_instance(&puzzle, ret, fake_argv, &failed))
		{
			print_error(WRITE_ERROR);
			return (1);
		}
	}
	return (failed || ferror(stdin));
}
