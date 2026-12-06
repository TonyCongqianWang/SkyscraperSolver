/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   singles_queue.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SINGLES_QUEUE_H
# define SINGLES_QUEUE_H
# include "puzzle_structs.h"

void	push_single(t_solver_state *solver, int item);
void	drain_singles(t_node_state *state);

#endif
