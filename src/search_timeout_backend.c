/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_backend.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"

#ifndef WORK_TIMEOUT

double	search_timeout_backend_origin(void)
{
	return (search_timeout_cpu_seconds());
}

double	search_timeout_backend_now(void)
{
	return (search_timeout_cpu_seconds());
}

int	search_timeout_backend_final(double deadline)
{
	(void)deadline;
	return (0);
}

int	search_timeout_model_query(int argc, char **argv)
{
	(void)argc;
	(void)argv;
	return (0);
}

#endif
