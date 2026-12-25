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
** Sets up the root. init_layers does its candidates: the digits that the given
** of a cell and the clues of its lines leave, whatever the other cells hold.
*/
void	init_root_domain(t_solver_state *puzzle);
void	init_layers(t_solver_state *puzzle);

#endif
