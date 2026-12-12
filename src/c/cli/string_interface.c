/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   string_interface.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:36 by towang            #+#    #+#             */
/*   Updated: 2025/01/28 20:55:43 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "string_interface.h"
#include "solution_storage_owned.h"
#include "puzzle_init.h"
#include "puzzle_text.h"

static int	parse_max_solution(char *str, t_sol_count *result)
{
	int	digit;

	*result = 1;
	if (!str)
		return (1);
	if (!*str)
		return (0);
	*result = 0;
	while (*str >= '0' && *str <= '9')
	{
		digit = *str - '0';
		if (*result > (MAX_SOL_COUNT - digit) / 10)
			return (0);
		*result = 10 * *result + digit;
		str++;
	}
	return (*str == '\0');
}

/* Clue values are checked before the solution storage is allocated. */
int	init_puzzle_from_constr_str(t_solver_state *puzzle, char *str,
		char *max_sol)
{
	int			size;
	int			i;
	t_sol_count	max_solutions;
	char		clues[4 * MAX_SIZE];

	puzzle->run.solutions = (0);
	if (!parse_max_solution(max_sol, &max_solutions))
		return (0);
	size = puzzle_text_clues(str, clues);
	if (!size || !init_puzzle(puzzle, size, max_solutions))
		return (0);
	i = 0;
	while (i < 4 * size)
	{
		set_puzzle_clue(puzzle, i, clues[i]);
		i++;
	}
	return (1);
}

int	set_puzzle_grid_to_str_vals(t_solver_state *puzzle, char *str)
{
	return (puzzle_text_grid(str, puzzle->run.size, puzzle->run.given_grid));
}
