/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_backend.h                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_BACKEND_H
# define SEARCH_TIMEOUT_BACKEND_H
# ifdef WORK_TIMEOUT
#  define SEARCH_TIMEOUT_ENV "SOLVER_WORK_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_CPU_TIMEOUT"
#  define SEARCH_TIMEOUT_CLI_WORK 1
# else
#  define SEARCH_TIMEOUT_ENV "SOLVER_CPU_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_WORK_TIMEOUT"
#  define SEARCH_TIMEOUT_CLI_WORK 0
# endif

/*
** Budget clocks in seconds; negative on failure or when unavailable.
** CPU time is per process, or per thread with SEARCH_TIMEOUT_THREAD_CPU.
** Work time is the WORK_TIMEOUT build's compiled model or, with
** SEARCH_TIMEOUT_RUNTIME_MODEL, the model set at run time.
*/
double	search_timeout_cpu_now(void);
double	search_timeout_work_now(void);
int		search_timeout_model_query(int argc, char **argv);

#endif
