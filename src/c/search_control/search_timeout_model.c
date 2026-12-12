/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_model.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"

#ifdef SEARCH_TIMEOUT_RUNTIME_MODEL
# ifdef WORK_TIMEOUT
#  error SEARCH_TIMEOUT_RUNTIME_MODEL replaces the compiled WORK_TIMEOUT model
# endif
# ifndef WORK_INSTRUMENTED
#  error SEARCH_TIMEOUT_RUNTIME_MODEL requires WORK_INSTRUMENTED
# endif

void	search_timeout_set_work_model(t_work_model *model,
			const double *coefficients, double intercept)
{
	int	i;

	i = -1;
	while (++i < WORK_COUNT)
		model->coefficients[i] = coefficients[i];
	model->intercept = intercept;
	model->set = 1;
}

void	search_timeout_clear_work_model(t_work_model *model)
{
	model->set = 0;
}

int	search_timeout_has_work_model(const t_work_model *model)
{
	return (model->set);
}

/*
** Must stay bit-identical to search_timeout_work_seconds(): the same
** summation order and types, built with -ffp-contract=off.
*/
double	search_timeout_work_now(const t_search_timeout *timeout)
{
	const t_work_model	*model;
	double				sum;
	int					i;

	model = timeout->work_model;
	if (!model || !model->set)
		return (-1.0);
	sum = 0.0;
	i = 0;
	while (i < WORK_COUNT)
	{
		sum += model->coefficients[i] * (double)work_get(timeout->work, i);
		i++;
	}
	return (model->intercept + sum);
}

#endif
