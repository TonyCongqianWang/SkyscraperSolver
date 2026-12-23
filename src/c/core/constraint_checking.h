/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   constraint_checking.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 21:31:47 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 20:46:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CONSTRAINT_CHECKING_H
# define CONSTRAINT_CHECKING_H
# include "puzzle_structs.h"

/*
** Bounds while scanning a line away from one clue: fwd_lb buildings are
** surely seen (the tallest building is counted from the start), lhs_ub
** cells so far may be seen, and the tallest height so far lies in
** [mlb, mub].
*/
typedef struct s_vis_scan
{
	int				fwd_lb;
	int				lhs_ub;
	int				mlb;
	int				mub;
	t_work_state	*work;
}	t_vis_scan;

void	scan_cell(t_vis_scan *scan, int span, int size);
int		check_line_clues(t_solver_state *puzzle, int line);
int		check_line_clues_with(t_solver_state *puzzle, int line, int cell,
			int bit);

#endif
