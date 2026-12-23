/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr.h                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNE_CHECK_CONSTR_H
# define PRUNE_CHECK_CONSTR_H

# include "puzzle_structs.h"
# include "line_support.h"

void	solve_line(t_solver_state *puzzle, int line);
int		is_line_small(const t_solver_state *puzzle, int line);
int		prune_unsupported(t_node_state *state, const t_line_support *ls,
			const int *cells);
void	copy_indices(t_work_state *work, int *grid, const int *cells, int size);

#endif
