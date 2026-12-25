/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_domain.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef ROOT_DOMAIN_H
# define ROOT_DOMAIN_H
# include "puzzle_structs.h"

/*
** Sets up the root: the digits left in each cell by its given and by what
** the clues rule out whatever the rest of the line holds. Queues the
** singles among them and marks the lines with clues as dirty.
*/
void	init_root_domain(t_solver_state *puzzle);

#endif
