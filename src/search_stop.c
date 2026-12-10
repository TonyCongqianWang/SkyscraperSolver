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

#include "search_stop.h"

void	search_stop_init(t_search_stop *stop)
{
	atomic_init(&stop->requested, 0);
}

void	search_request_stop(t_search_stop *stop)
{
	atomic_store_explicit(&stop->requested, 1, memory_order_relaxed);
}

void	search_clear_stop(t_search_stop *stop)
{
	atomic_store_explicit(&stop->requested, 0, memory_order_relaxed);
}

int	search_stop_requested(const t_search_stop *stop)
{
	return (atomic_load_explicit(&stop->requested, memory_order_relaxed));
}
