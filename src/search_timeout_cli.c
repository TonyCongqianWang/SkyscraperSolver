/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_cli.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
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

/* The CLI has one seconds budget, measured in work units by WORK_TIMEOUT. */
static void	configure_budget(double seconds, t_node_count nodes)
{
	t_search_budget	budget;

	budget.main_nodes = nodes;
	budget.cpu_seconds = 0;
	budget.work_seconds = 0;
	if (SEARCH_TIMEOUT_CLI_WORK)
		budget.work_seconds = seconds;
	else
		budget.cpu_seconds = seconds;
	search_timeout_set_budget(&budget);
}

int	search_timeout_configure_cli(const t_cli_env *env)
{
	double			seconds;
	t_node_count	nodes;

	g_report = env->search_status != NULL || env->timeout || env->node_limit;
	if ((env->timeout && env->node_limit) || env->other_timeout)
		return (0);
	seconds = 0;
	nodes = 0;
	if (env->timeout)
		seconds = parse_seconds(env->timeout);
	if (env->node_limit)
		nodes = parse_node_limit(env->node_limit);
	if ((env->timeout && !seconds) || (env->node_limit && !nodes))
		return (0);
	configure_budget(seconds, nodes);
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
