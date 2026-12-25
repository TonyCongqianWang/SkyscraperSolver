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
# define STATE_ONES 0x0101010101010101ULL

/*
** One side of the line, cells numbered from its clue on. reach[k] holds the
** states after k cells, needed[k] those with the tallest digit in the next
** cell that complete the line. The side is passed up to cell end; right_count
** masks the states with the clue's count.
*/
typedef struct s_line_side
{
	int		end;
	int		digits[MAX_SIZE];
	int		support[MAX_SIZE];
	t_u64	right_count;
	t_u64	reach[MAX_SIZE + 1];
	t_u64	hidden[MAX_SIZE + 1];
	t_u64	needed[MAX_SIZE + 1];
}	t_line_side;

/*
** support: the digits left per cell. is_open: whether the clues may still
** rule out something after digits are removed; if not, every way to complete
** the line obeys them.
*/
typedef struct s_line_support
{
	t_line_side	sides[2];
	int			support[MAX_SIZE];
	int			is_open;
}	t_line_support;

/* line_sweep.c */
void	sweep_out(t_line_side *side, const t_u64 *digit_states);
void	sweep_back(t_line_side *side, const t_u64 *digit_states);
/* line_support.c: 0 when the line cannot be completed. */
int		find_line_support(const t_solver_state *puzzle, int line,
			t_line_support *result);

#endif
