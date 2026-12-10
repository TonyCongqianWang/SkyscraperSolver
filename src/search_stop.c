/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_stop.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"

#ifdef PYTHON_INTERFACE
# include <stdatomic.h>

static atomic_int	g_stop_requested;

void	search_request_stop(void)
{
	atomic_store_explicit(&g_stop_requested, 1, memory_order_relaxed);
}

void	search_clear_stop(void)
{
	atomic_store_explicit(&g_stop_requested, 0, memory_order_relaxed);
}

int	search_stop_requested(void)
{
	return (atomic_load_explicit(&g_stop_requested, memory_order_relaxed));
}

#else

int	search_stop_requested(void)
{
	return (0);
}

#endif
