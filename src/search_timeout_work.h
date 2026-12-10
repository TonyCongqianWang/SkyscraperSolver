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

double		search_timeout_work_seconds(void);
const char	*search_timeout_work_model_sha256(void);

/*
** Runtime work model (SEARCH_TIMEOUT_RUNTIME_MODEL builds only). The
** coefficients are in work counter order; callers validate them.
*/
void		search_timeout_set_work_model(const double *coefficients,
				double intercept);
void		search_timeout_clear_work_model(void);
int			search_timeout_has_work_model(void);

#endif
