/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   propagation.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PROPAGATION_H
# define PROPAGATION_H
# include "puzzle_structs.h"

/*
** Places the queued singles and runs line support on the lines they touch
** until nothing changes; 0 on a contradiction.
*/
int	propagate(t_solver_state *puzzle);

#endif
