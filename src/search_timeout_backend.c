/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_backend.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"

#ifndef SEARCH_TIMEOUT_THREAD_CPU

double	search_timeout_cpu_now(void)
{
	return (search_timeout_cpu_seconds());
}

#endif

#ifndef WORK_TIMEOUT

int	search_timeout_model_query(int argc, char **argv)
{
	(void)argc;
	(void)argv;
	return (0);
}

#endif

#if !defined(WORK_TIMEOUT) && !defined(SEARCH_TIMEOUT_RUNTIME_MODEL)

double	search_timeout_work_now(void)
{
	return (-1.0);
}

#endif
