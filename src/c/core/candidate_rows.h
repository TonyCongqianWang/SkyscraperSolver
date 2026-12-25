/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidate_rows.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CANDIDATE_ROWS_H
# define CANDIDATE_ROWS_H
# include "puzzle_structs.h"

/*
** Candidates outside of a node: spots[y] are those of row y as its layer has
** them, the placed ones included.
*/
typedef struct s_candidate_rows
{
	t_spots	spots[MAX_SIZE];
}		t_candidate_rows;

void	add_candidates(const t_node_state *node, int size,
			t_candidate_rows *rows);
/*
** Removes all other candidates from the current node and propagates; 0 on a
** contradiction.
*/
int		keep_only(t_solver_state *puzzle, const t_candidate_rows *rows);

#endif
