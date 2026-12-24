/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_SUPPORT_H
# define LINE_SUPPORT_H
# include "puzzle_structs.h"

/*
** What the clues of a line leave its cells, by a relaxation of the line: the
** tallest building is tried at each of its places, and from each clue up to
** it the cells are passed one by one. What was passed is reduced to its
** tallest building and the number of buildings seen. That forgets which
** buildings were used, so a building may count twice: the result can keep
** digits no permutation has, and it never drops one that some permutation
** has. A line with a single candidate per cell is checked exactly.
**
** A set of such states is one word: byte m, bit c - 1 stands for "digit m is
** the tallest and c buildings are seen". The tallest digit of the line hides
** everything behind it, so 8 bytes and 8 bits suffice for size 9.
*/

/*
** One side of the line, cells numbered from its clue on. digits holds the
** candidates below the tallest building, one byte per digit; cell k has bit
** first + k * step in each. support has the same form. reach[k] holds the
** states after k cells, needed[k] those with the tallest digit in the next
** cell that complete the line. The side is passed up to cell end; right_count
** masks the states with the clue's count.
*/
typedef struct s_line_side
{
	t_u64	digits;
	t_u64	support;
	int		first;
	int		step;
	int		end;
	t_u64	right_count;
	t_u64	reach[MAX_SIZE];
	t_u64	hidden[MAX_SIZE];
	t_u64	needed[MAX_SIZE];
}	t_line_side;

/*
** kept: the line's layer in its view, less the candidates without support;
** has_lost: whether there were any. is_fixed: whether the tallest building had
** one place. is_open: whether the clues can still rule out something; if not,
** every way to complete the line obeys them.
*/
typedef struct s_line_support
{
	t_line_side	sides[2];
	t_u64		kept[PART_COUNT];
	int			is_fixed;
	int			has_lost;
	int			is_open;
}	t_line_support;

/* line_sweep.c */
void	sweep_out(t_line_side *side);
void	sweep_back(t_line_side *side);
/*
** line_join.c: the places left of the tallest digit; marks in needed the
** states it can follow and sets is_open.
*/
int		join_places(t_line_support *line, int size, int places);
/* line_support.c: 0 when the line cannot be completed. */
int		find_line_support(const t_solver_state *puzzle, int line,
			t_line_support *result);
/* full_line.c: whether a line without open cells obeys its clues. */
int		is_full_line_valid(const t_solver_state *puzzle, int line);

#endif
