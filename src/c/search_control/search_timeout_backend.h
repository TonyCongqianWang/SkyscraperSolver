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
# include "search_timeout.h"

/*
** Budget clocks in seconds; negative on failure or when unavailable.
** CPU time is per process, or per thread with SEARCH_TIMEOUT_THREAD_CPU.
** Work time is the WORK_TIMEOUT build's compiled model or, with
** SEARCH_TIMEOUT_RUNTIME_MODEL, the instance's model, applied to the
** instance's counters (both given to search_timeout_init).
** The wall clock bounds the CPU time a thread can have used. Several threads
** can outrun it, so it is unavailable where CPU time is per process.
*/
double	search_timeout_cpu_now(void);
double	search_timeout_wall_now(void);
double	search_timeout_work_now(const t_search_timeout *timeout);

/* search_timeout_cpu.c */
int		search_timeout_clock_expired(t_search_timeout *timeout, double now,
			double deadline);
void	search_timeout_cpu_start(t_search_timeout *timeout);
int		search_timeout_cpu_expired(t_search_timeout *timeout);

#endif
