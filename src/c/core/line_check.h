/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_check.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_CHECK_H
# define LINE_CHECK_H
# include "puzzle_structs.h"

/*
** The tallest building of the line is placed. Checks both clues that are not
** settled, removes the candidates they rule out and sets has_lost if there
** were any; 0 when a clue cannot be met.
*/
int	check_line(t_solver_state *puzzle, int line, int *has_lost);

#endif
