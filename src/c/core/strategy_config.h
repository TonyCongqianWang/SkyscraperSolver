/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   strategy_config.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/09 16:48:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/09 16:48:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef STRATEGY_CONFIG_H
# define STRATEGY_CONFIG_H

typedef struct s_constr_limits
{
	double	min_entropy;
	double	max_entropy;
	int		global_min_entropy;
}				t_constr_limits;

/*
** Validity check after a grid operation. With run_prop, dirty lines also run
** line support within the constraint limits; rounds after the first
** keep propagating while the entropy stays above continue_min_entropy,
** raised by continue_slope per round.
*/
typedef struct s_check_mode
{
	int				run_constr;
	int				run_prop;
	int				continue_min_entropy;
	t_constr_limits	constr;
}				t_check_mode;

extern const t_check_mode	g_check_constr;

#endif
