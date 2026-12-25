/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_grid.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:36 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 23:14:29 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "print_grid.h"
#include "print_io.h"
#include "solution_storage.h"

void	print_solution_grid(t_write_text write_text,
			const t_solution *solution, int size, int append_nl)
{
	int		counter;
	char	val;

	counter = 0;
	while (counter < size * size)
	{
		val = '0' + solution->values[counter];
		put_char(write_text, val);
		if (counter % size != size - 1)
		{
			put_char(write_text, ' ');
		}
		else
		{
			put_char(write_text, '\n');
		}
		counter++;
	}
	if (append_nl)
		put_char(write_text, '\n');
}

static void	set_domain(char *text, int digits, int size)
{
	int	digit;

	text[0] = ' ';
	digit = -1;
	while (++digit < size)
	{
		text[digit + 1] = '.';
		if (digits >> digit & 1)
			text[digit + 1] = '1' + digit;
	}
}

/* Whole lines, as a write per character would take longer than the search. */
void	print_solution_domains(t_write_text write_text,
			const t_solver_state *puzzle)
{
	char	line[MAX_SIZE * (MAX_SIZE + 1) + 1];
	int		length;
	int		row;
	int		column;

	print_message(write_text, "\nDomains:");
	length = puzzle->run.size * (puzzle->run.size + 1);
	line[length] = '\n';
	row = -1;
	while (++row < puzzle->run.size)
	{
		column = -1;
		while (++column < puzzle->run.size)
			set_domain(line + column * (puzzle->run.size + 1),
				get_solution_digits(puzzle, row, column), puzzle->run.size);
		write_text(line, length + 1);
	}
}
