/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidates.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "placement.h"

void	place_candidate(t_solver_state *puzzle, t_candidate candidate)
{
	if (puzzle->run.size < MAX_SIZE)
		place(puzzle, &(t_placement){candidate, VIEW_COUNT, 1});
	else
		place(puzzle, &(t_placement){candidate, VIEW_COUNT, PART_COUNT});
}
