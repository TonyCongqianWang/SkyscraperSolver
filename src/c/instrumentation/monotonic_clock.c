/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   monotonic_clock.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#define _POSIX_C_SOURCE 200809L
#include "monotonic_clock.h"
#ifdef _WIN32
# include <windows.h>
#else
# include <time.h>
#endif

#ifdef _WIN32

int	monotonic_nanoseconds(unsigned long long *ns)
{
	LARGE_INTEGER		tick;
	LARGE_INTEGER		freq;
	unsigned long long	rest;

	if (!QueryPerformanceCounter(&tick) || !QueryPerformanceFrequency(&freq)
		|| freq.QuadPart <= 0)
		return (0);
	rest = (unsigned long long)(tick.QuadPart % freq.QuadPart);
	*ns = (unsigned long long)(tick.QuadPart / freq.QuadPart) * 1000000000ULL
		+ rest * 1000000000ULL / (unsigned long long)freq.QuadPart;
	return (1);
}

#else

int	monotonic_nanoseconds(unsigned long long *ns)
{
	struct timespec	now;

	if (clock_gettime(CLOCK_MONOTONIC, &now))
		return (0);
	*ns = (unsigned long long)now.tv_sec * 1000000000ULL
		+ (unsigned long long)now.tv_nsec;
	return (1);
}

#endif
