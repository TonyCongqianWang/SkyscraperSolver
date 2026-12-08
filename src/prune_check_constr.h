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
# include "strategy_config.h"
# include "line_support.h"

void	prune_check_constr(t_solver_state *puzzle, unsigned int lines,
			const t_constr_limits *limits);
int		process_constraint(t_solver_state *puzzle, int idx, int size,
			const t_constr_limits *limits);
int		collect_domains(t_node_state *state, int *grid_indices,
			int size, int *cell_domains);
int		prune_unsupported(t_node_state *state, const t_line_support *ls,
			const int *cells);
void	copy_indices(t_solver_state *puzzle, int *grid, int size);
int		check_ratios(t_solver_state *puzzle, int constr_idx, int size,
			const t_constr_limits *limits);

#endif
