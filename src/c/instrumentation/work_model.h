/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_model.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef WORK_MODEL_H
# define WORK_MODEL_H
# include "work_instrumentation.h"

/*
** The work model of a solver instance (t_solver_state.work_model), kept across
** its solves: predicted seconds are the intercept plus the seconds per count
** of each work counter. A zeroed model is unset. Callers validate the values.
** Without instrumented counters there is nothing to predict.
*/
typedef struct s_work_model
{
	double	coefficients[WORK_COUNT];
	double	intercept;
	int		set;
}	t_work_model;

double	work_model_seconds(const t_work_model *model, const t_work_state *work);

#endif
