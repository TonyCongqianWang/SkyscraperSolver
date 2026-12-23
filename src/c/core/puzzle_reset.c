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
** one), but keeps its clock anchor. The node storage is written before it
** is read, so only the root is cleared. The pending stop request is kept, so
** a concurrent request survives setup.
*/
void	reset_instance_state(t_solver_state *puzzle)
{
	t_cpu_anchor	anchor;

	memset(&puzzle->run, 0, offsetof(t_puzzle_run, sol_node_storage));
	memset(&puzzle->run.node_stack[0], 0, sizeof(puzzle->run.node_stack[0]));
	anchor = puzzle->timeout.anchor;
	memset(&puzzle->timeout, 0, sizeof(puzzle->timeout));
	puzzle->timeout.anchor = anchor;
}
