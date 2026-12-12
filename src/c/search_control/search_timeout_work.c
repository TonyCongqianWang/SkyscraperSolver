/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_work.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout_work.h"

#ifdef WORK_TIMEOUT
# ifndef WORK_INSTRUMENTED
#  error WORK_TIMEOUT requires WORK_INSTRUMENTED
# endif
# include "work_calibration_coefficients.h"

double	search_timeout_work_seconds(const t_work_state *work)
{
	double	sum;
	int		i;

	sum = 0.0;
	i = 0;
	while (i < WORK_COUNT)
	{
		sum += g_work_coefficients[i] * (double)work_get(work, i);
		i++;
	}
	return (g_work_intercept + sum);
}

const char	*search_timeout_work_model_sha256(void)
{
	return (g_work_model_sha256);
}

#endif
