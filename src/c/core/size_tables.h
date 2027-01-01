/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   size_tables.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SIZE_TABLES_H
# define SIZE_TABLES_H
# include "puzzle_structs.h"

/* Rebuilds the tables when the size or the parameters changed. */
void	prepare_size_tables(t_solver_state *puzzle);
/* spot_tables.c, clue_tables.c, prior_tables.c: the tables by these names. */
void	init_spots(t_size_tables *tables, int size);
void	init_clue_digits(t_size_tables *tables, int size);
void	init_priors(t_size_tables *tables, int size);

/*
** line_ways.c: ways.at[a][b][digit][place] counts the permutations with the
** clues a and b, 0 for any, that have the digit there. count_ways adds up all
** of a pair of clues.
*/
typedef struct s_ways
{
	t_u32	at[MAX_SIZE + 1][MAX_SIZE + 1][MAX_SIZE][MAX_SIZE];
}		t_ways;

void	init_line_ways(t_ways *ways, int size);
t_u32	count_ways(t_u32 places[MAX_SIZE][MAX_SIZE]);

#endif
