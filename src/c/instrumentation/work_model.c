/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_model.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_model.h"

#ifdef WORK_INSTRUMENTED

/*
** The Python tools (predict_rows) sum in the same order, so both predict the
** same time bit for bit; -ffp-contract=off keeps it so.
*/
double	work_model_seconds(const t_work_model *model, const t_work_state *work)
{
	double	sum;
	int		i;

	sum = 0.0;
	i = 0;
	while (i < WORK_COUNT)
	{
		sum += model->coefficients[i] * (double)work_get(work, i);
		i++;
	}
	return (model->intercept + sum);
}

#else

double	work_model_seconds(const t_work_model *model, const t_work_state *work)
{
	(void)model;
	(void)work;
	return (0.0);
}

#endif
