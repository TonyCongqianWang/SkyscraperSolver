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

#include "search_timeout_work.h"
#include "search_timeout_backend.h"

#ifdef SEARCH_TIMEOUT_RUNTIME_MODEL
# ifdef WORK_TIMEOUT
#  error SEARCH_TIMEOUT_RUNTIME_MODEL replaces the compiled WORK_TIMEOUT model
# endif
# ifndef WORK_INSTRUMENTED
#  error SEARCH_TIMEOUT_RUNTIME_MODEL requires WORK_INSTRUMENTED
# endif
# include "work_instrumentation.h"

static double	g_model_coefficients[WORK_COUNT];
static double	g_model_intercept;
static int		g_model_set;

void	search_timeout_set_work_model(const double *coefficients,
			double intercept)
{
	int	i;

	i = -1;
	while (++i < WORK_COUNT)
		g_model_coefficients[i] = coefficients[i];
	g_model_intercept = intercept;
	g_model_set = 1;
}

void	search_timeout_clear_work_model(void)
{
	g_model_set = 0;
}

int	search_timeout_has_work_model(void)
{
	return (g_model_set);
}

/*
** Must stay bit-identical to search_timeout_work_seconds(): the same
** summation order and types, built with -ffp-contract=off.
*/
double	search_timeout_work_now(void)
{
	double	sum;
	int		i;

	if (!g_model_set)
		return (-1.0);
	sum = 0.0;
	i = 0;
	while (i < WORK_COUNT)
	{
		sum += g_model_coefficients[i] * (double)work_get(i);
		i++;
	}
	return (g_model_intercept + sum);
}

#endif
