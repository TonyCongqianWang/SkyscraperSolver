/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_work.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_WORK_H
# define SEARCH_TIMEOUT_WORK_H
# include "work_instrumentation.h"

/*
** A runtime work model (SEARCH_TIMEOUT_RUNTIME_MODEL builds), owned by a
** solver instance (t_solver_state.work_model) and kept across its solves.
** A zeroed model is unset. The coefficients are seconds per count in work
** counter order; callers validate them.
*/
typedef struct s_work_model
{
	double	coefficients[WORK_COUNT];
	double	intercept;
	int		set;
}	t_work_model;

double		search_timeout_work_seconds(const t_work_state *work);
const char	*search_timeout_work_model_sha256(void);
void		search_timeout_set_work_model(t_work_model *model,
				const double *coefficients, double intercept);
void		search_timeout_clear_work_model(t_work_model *model);
int			search_timeout_has_work_model(const t_work_model *model);

#endif
