/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_thread_clock.c                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#define _POSIX_C_SOURCE 200809L
#include "search_timeout_backend.h"
#ifdef _WIN32
# include <windows.h>
#else
# include <time.h>
#endif

#ifdef SEARCH_TIMEOUT_THREAD_CPU
# ifdef _WIN32

static double	filetime_seconds(FILETIME time)
{
	ULARGE_INTEGER	value;

	value.LowPart = time.dwLowDateTime;
	value.HighPart = time.dwHighDateTime;
	return ((double)(value.QuadPart * 100ULL) / 1e9);
}

double	search_timeout_cpu_now(void)
{
	FILETIME	creation;
	FILETIME	exit_time;
	FILETIME	kernel;
	FILETIME	user;

	if (!GetThreadTimes(GetCurrentThread(), &creation, &exit_time,
			&kernel, &user))
		return (-1.0);
	return (filetime_seconds(kernel) + filetime_seconds(user));
}

double	search_timeout_wall_now(void)
{
	LARGE_INTEGER	tick;
	LARGE_INTEGER	freq;

	if (!QueryPerformanceCounter(&tick) || !QueryPerformanceFrequency(&freq)
		|| freq.QuadPart <= 0)
		return (-1.0);
	return ((double)tick.QuadPart / (double)freq.QuadPart);
}

# else

double	search_timeout_cpu_now(void)
{
	struct timespec	now;

	if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &now))
		return (-1.0);
	return ((double)((unsigned long long)now.tv_sec * 1000000000ULL
		+ (unsigned long long)now.tv_nsec) / 1e9);
}

double	search_timeout_wall_now(void)
{
	struct timespec	now;

	if (clock_gettime(CLOCK_MONOTONIC, &now))
		return (-1.0);
	return ((double)now.tv_sec + (double)now.tv_nsec / 1e9);
}

# endif
#endif
