/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   stdin_options.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/31 00:38:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "stdin_options.h"
#include "argument_parsing.h"
#include "string_interface.h"
#include "print_io.h"

#include <string.h>

int	has_stdin_flag(int argc, char **argv)
{
	int	i;

	i = 1;
	while (i < argc)
	{
		if (strcmp(argv[i], "--stdin") == 0)
			return (1);
		i++;
	}
	return (0);
}

/*
** Sets max_solutions to the value of -s, or to 0 without one. Returns 0 if the
** arguments are not --stdin with at most one valid -s before or after it.
*/
int	find_max_solutions_arg(int argc, char **argv, char **max_solutions)
{
	t_sol_count	limit;

	*max_solutions = 0;
	if (argc == 4 && strcmp(argv[1], "-s") == 0
		&& strcmp(argv[3], "--stdin") == 0)
		*max_solutions = argv[2];
	else if (argc == 4 && strcmp(argv[1], "--stdin") == 0
		&& strcmp(argv[2], "-s") == 0)
		*max_solutions = argv[3];
	else if (argc != 2)
	{
		print_error(USAGE_ERROR);
		return (0);
	}
	if (parse_max_solution(*max_solutions, &limit))
		return (1);
	print_error(MAX_SOLUTIONS_ERROR);
	return (0);
}
