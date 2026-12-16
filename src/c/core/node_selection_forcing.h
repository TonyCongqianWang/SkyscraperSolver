/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_forcing.h                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef NODE_SELECTION_FORCING_H
# define NODE_SELECTION_FORCING_H
# include "puzzle_structs.h"

/*
** Per line (rows 0..N-1, columns N..2N-1) and value: the cells where the
** value is a candidate, and the open two-candidate cells holding it.
*/
typedef struct s_forcing_counts
{
	double			weight;
	unsigned char	places[MAX_N_CONSTR_PAIRS][MAX_SIZE + 1];
	unsigned char	pairs[MAX_N_CONSTR_PAIRS][MAX_SIZE + 1];
}	t_forcing_counts;

int		init_forcing_counts(t_node_state *node, t_forcing_counts *fc);
double	forcing_term(t_node_state *node, const t_forcing_counts *fc,
			int cell, int value);

#endif
