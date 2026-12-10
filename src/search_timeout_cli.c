/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_cli.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"
#include <errno.h>
#include <float.h>
#include <stdio.h>
#include <stdlib.h>

static int	g_report;

static double	parse_seconds(const char *text)
{
	char	*end;
	double	value;

	errno = 0;
	value = strtod(text, &end);
	if (errno || end == text || *end || !(value > 0 && value <= DBL_MAX))
		return (0);
	return (value);
}

static t_node_count	parse_node_limit(const char *text)
{
	char			*end;
	t_node_count	value;

	errno = 0;
	value = strtoull(text, &end, 10);
	if (errno || *text < '0' || *text > '9' || *end)
		return (0);
	return (value);
}

int	search_timeout_configure_from_env(void)
{
	const char		*cpu;
	const char		*limit;
	double			seconds;
	t_node_count	nodes;

	cpu = getenv(SEARCH_TIMEOUT_ENV);
	limit = getenv("SOLVER_MAIN_NODE_LIMIT");
	g_report = getenv("SOLVER_SEARCH_STATUS") != NULL || cpu || limit;
	if ((cpu && limit) || getenv(SEARCH_TIMEOUT_OTHER_ENV))
		return (0);
	seconds = 0;
	nodes = 0;
	if (cpu)
		seconds = parse_seconds(cpu);
	if (limit)
		nodes = parse_node_limit(limit);
	if ((cpu && !seconds) || (limit && !nodes))
		return (0);
	search_timeout_configure(seconds, nodes);
	return (1);
}

void	search_timeout_report(void)
{
	if (search_timeout_failed())
	{
		fprintf(stderr,
			"Invalid search timeout configuration or clock failure\n");
		exit(EXIT_FAILURE);
	}
	if (!g_report)
		return ;
	if (search_timeout_stopped())
		printf("SEARCH_STATUS timeout\n");
	else
		printf("SEARCH_STATUS complete\n");
}
