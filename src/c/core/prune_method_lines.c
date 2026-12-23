/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_method_lines.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_method_lines.h"
#include "prune_check_constr.h"

/*
** Visibility propagation applies to open lines with a clue whose relative
** entropy lies within the configured window.
*/
unsigned int	constr_lines(t_solver_state *puzzle,
					const t_prune_routine_cfg *cfg, unsigned int open)
{
	unsigned int	lines;
	int				line;

	lines = 0;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		if ((open & puzzle->run.clued_lines & (1u << line))
			&& check_ratios(puzzle, line, &cfg->constr))
			lines |= 1u << line;
	}
	return (lines);
}
