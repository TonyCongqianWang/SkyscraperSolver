/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_config.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 10:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 10:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_config.h"

/* A zeroed instance starts with the compiled defaults. */
void	solver_config_ensure(t_solver_config *config)
{
	if (config->ready)
		return ;
	config->params = *solver_params_default();
	config->prepared_size = 0;
	config->ready = 1;
}

double	get_sel_candidate_weight(const t_solver_params *params, int size)
{
	if (size <= 7)
		return (params->sel_candidate_weight_le7);
	if (size == 8)
		return (params->sel_candidate_weight_s8);
	return (params->sel_candidate_weight_s9);
}

#ifdef SKY_MUTABLE_PARAMETERS

/* Copies the values; the tables are prepared again on the next solve. */
void	solver_config_set(t_solver_config *config,
			const t_solver_params *values)
{
	config->params = *values;
	config->prepared_size = 0;
	config->ready = 1;
}

const t_solver_params	*solver_params(const t_solver_state *puzzle)
{
	return (&puzzle->config.params);
}
#else

/* The instance's copy equals the defaults: return the constant object. */
const t_solver_params	*solver_params(const t_solver_state *puzzle)
{
	(void)puzzle;
	return (solver_params_default());
}
#endif
