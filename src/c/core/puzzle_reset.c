/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_reset.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_init.h"
#include <stddef.h>
#include <string.h>

/*
** Starts a new puzzle on the instance, member by member (puzzle_structs.h):
** clears the per-puzzle state and the budget (none until the caller sets
** one). The nodes are written before they are read, so they are left alone.
** The pending stop request is kept, so a concurrent request survives setup.
*/
void	reset_instance_state(t_solver_state *puzzle)
{
	memset(&puzzle->run, 0, offsetof(t_puzzle_run, single_solution));
	memset(&puzzle->timeout, 0, sizeof(puzzle->timeout));
}
