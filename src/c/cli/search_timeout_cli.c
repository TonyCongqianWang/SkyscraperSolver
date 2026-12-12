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
#include "search_timeout_cli.h"
#include <errno.h>
#include <float.h>
#include <stdio.h>
#include <stdlib.h>

static int				g_report;
static t_search_budget	g_budget;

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
	g_budget.main_nodes = nodes;
	if (SEARCH_TIMEOUT_CLI_WORK)
		g_budget.work_seconds = seconds;
	else
		g_budget.cpu_seconds = seconds;
	return (1);
}

/* The CLI has one seconds budget, measured in work units by WORK_TIMEOUT. */
void	search_timeout_apply_cli(t_search_timeout *timeout)
{
	search_timeout_set_budget(timeout, &g_budget);
}

void	search_timeout_report(const t_search_timeout *timeout)
{
	if (search_timeout_failed(timeout))
	{
		fprintf(stderr,
			"Invalid search timeout configuration or clock failure\n");
		exit(EXIT_FAILURE);
	}
	if (!g_report)
		return ;
	if (search_timeout_stopped(timeout))
		printf("SEARCH_STATUS timeout\n");
	else
		printf("SEARCH_STATUS complete\n");
}
