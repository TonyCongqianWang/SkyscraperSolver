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

/* Adds all candidates of a node, the placed ones included. */
void	add_candidates(const t_node_state *node, int size,
			t_candidate_rows *rows);
/* Removes all others from the current node. */
void	keep_only(t_solver_state *puzzle, const t_candidate_rows *rows);

#endif
