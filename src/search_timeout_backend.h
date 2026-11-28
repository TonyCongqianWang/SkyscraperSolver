/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_backend.h                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_BACKEND_H
# define SEARCH_TIMEOUT_BACKEND_H
# ifdef WORK_TIMEOUT
#  define SEARCH_TIMEOUT_ENV "SOLVER_WORK_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_CPU_TIMEOUT"
# else
#  define SEARCH_TIMEOUT_ENV "SOLVER_CPU_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_WORK_TIMEOUT"
# endif

double	search_timeout_backend_origin(void);
double	search_timeout_backend_now(void);
int		search_timeout_backend_final(double deadline);
int		search_timeout_model_query(int argc, char **argv);

#endif
