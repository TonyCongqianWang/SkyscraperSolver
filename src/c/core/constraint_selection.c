/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   constraint_selection.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42heilbronn.de>     +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 21:31:51 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 17:45:32 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "constraint_selection.h"

void	set_active_constraint(t_solver_state *puzzle, int constr_idx)
{
	puzzle->run.constr_bounds.cur_c_pair
		= puzzle->run.constraint_pairs[constr_idx];
}
