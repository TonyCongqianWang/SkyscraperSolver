/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   entropy_charge.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "entropy.h"

/* The cell went from old_count to count candidates. */
void	charge_cell(t_node_state *state, int cell, int old_count,
			int count)
{
	const int	*lines;
	int			entropy;

	lines = state->solver->tables.cell_lines[cell];
	entropy = state->solver->tables.cell_entropy_cum[old_count]
		- state->solver->tables.cell_entropy_cum[count];
	state->domain.remaining_entropy -= entropy;
	state->domain.cell_entropy[lines[0]] -= entropy;
	state->domain.cell_entropy[lines[1]] -= entropy;
}

/* A digit of the line went from old_count to count positions. */
void	charge_digit(t_node_state *state, int line, int old_count,
			int count)
{
	int	entropy;

	entropy = state->solver->tables.constr_entropy_cum[old_count]
		- state->solver->tables.constr_entropy_cum[count];
	state->domain.remaining_entropy -= entropy;
	state->domain.digit_entropy[line] -= entropy;
}
