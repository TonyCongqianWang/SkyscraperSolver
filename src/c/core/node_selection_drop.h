/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef NODE_SELECTION_DROP_H
# define NODE_SELECTION_DROP_H
# include "puzzle_structs.h"

/*
** Entropy an assignment (pos) or a removal (neg) drops before any
** propagation, weighted alone and as their product (both branches drop a
** lot: a balanced split), from per-line and per-cell sums. Lines are columns
** 0..N-1 and rows N..2N-1, values 1..N.
** dl: drop of one place of a value in a line; coll: drop of a line value
** collapsing to one place; peers: summed drops of every cell holding the
** value in the line (its candidate and its perpendicular place); others:
** per cell, the place drops of all its candidates.
*/
typedef struct s_drop_terms
{
	double	w_pos;
	double	w_neg;
	double	w_prod;
	double	norm;
	int		dl[MAX_N_CONSTR_PAIRS][MAX_SIZE + 1];
	int		coll[MAX_N_CONSTR_PAIRS][MAX_SIZE + 1];
	int		peers[MAX_N_CONSTR_PAIRS][MAX_SIZE + 1];
	int		others[MAX_CELL_COUNT];
}	t_drop_terms;

int		init_drop_terms(t_node_state *node, t_drop_terms *dt);
double	drop_term(t_node_state *node, const t_drop_terms *dt,
			int cell, int value);

#endif
