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
** exact line support within the constraint limits; rounds after the first
** keep propagating while the entropy stays above continue_min_entropy.
*/
typedef struct s_check_mode
{
	int				run_constr;
	int				run_prop;
	int				continue_min_entropy;
	t_constr_limits	constr;
}				t_check_mode;

extern const t_check_mode	g_check_constr;

typedef enum e_selection_criterion
{
	SELECT_MAX,
	SELECT_MIN
}	t_selection_criterion;

typedef enum e_order_refresh
{
	ORDER_COMPACT,
	ORDER_RESCORE,
	ORDER_SORT,
	ORDER_REFRESH_COUNT
}	t_order_refresh;

typedef struct s_node_select_config
{
	t_selection_criterion	criterion;
	int						refresh_period[ORDER_REFRESH_COUNT];
}	t_node_select_config;

#endif
