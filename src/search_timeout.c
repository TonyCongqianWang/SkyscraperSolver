/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include "search_timeout_backend.h"

static double       g_seconds;
static double       g_deadline;
static t_node_count g_limit;
static t_node_count g_last;
static int          g_report;
static int          g_stopped;
static int          g_error;
static atomic_int   g_stop_requested = ATOMIC_VAR_INIT(0);

void search_request_stop(void)
{
    atomic_store_explicit(&g_stop_requested, 1, memory_order_relaxed);
}

void search_clear_stop(void)
{
    atomic_store_explicit(&g_stop_requested, 0, memory_order_relaxed);
}

int search_stop_requested(void)
{
    return atomic_load_explicit(&g_stop_requested, memory_order_relaxed);
}

/* Only CLI entry points call this. No environment reads in solve_puzzle. */
int search_timeout_configure_from_env(void)
{
    const char *cpu = getenv(SEARCH_TIMEOUT_ENV);
    const char *limit = getenv("SOLVER_MAIN_NODE_LIMIT");
    char *end;

    g_seconds = 0;
    g_limit = 0;
    g_report = getenv("SOLVER_SEARCH_STATUS") != NULL || cpu || limit;
    if ((cpu && limit) || getenv(SEARCH_TIMEOUT_OTHER_ENV))
        return 0;
    if (cpu)
    {
        errno = 0;
        g_seconds = strtod(cpu, &end);
        if (errno || end == cpu || *end || !isfinite(g_seconds)
            || g_seconds <= 0)
            return 0;
    }
    if (limit)
    {
        errno = 0;
        g_limit = strtoull(limit, &end, 10);
        if (errno || *limit < '0' || *limit > '9' || *end || !g_limit)
            return 0;
    }
    return 1;
}

void search_timeout_init(void)
{
    double now;

    g_deadline = 0;
    g_last = 0;
    g_stopped = 0;
    g_error = 0;
    if (g_seconds > 0)
    {
        now = search_timeout_backend_origin();
        if (now < 0 || !isfinite(now + g_seconds))
            g_error = 1;
        else
            g_deadline = now + g_seconds;
    }
}

int search_timeout_check(t_node_count main_nodes)
{
    double now;

#ifdef PYTHON_INTERFACE
    /* Check even if no native budget or same main node since last poll. */
    if (search_stop_requested())
        g_stopped = 1;
#endif
    if (g_stopped || g_error)
        return 1;
    if (!g_seconds && !g_limit)
        return 0;
    if (main_nodes == g_last)
        return 0;
    g_last = main_nodes;
    if (g_seconds > 0)
    {
        now = search_timeout_backend_now();
        if (now < 0 || !isfinite(now))
            g_error = 1;
        else
            g_stopped = (now >= g_deadline);
    }
    else
        g_stopped = (main_nodes >= g_limit);
    return g_stopped || g_error;
}

int search_timeout_stopped(void)
{
    return g_stopped;
}

int search_timeout_failed(void)
{
    return g_error;
}

/* CLI-only reporting, including existing calibrated final work check. */
void search_timeout_report(void)
{
    if (g_error)
    {
        fprintf(stderr, "Invalid search timeout configuration or clock failure\n");
        exit(EXIT_FAILURE);
    }
    if (!g_report)
        return;
    if (g_seconds > 0 && search_timeout_backend_final(g_deadline))
        g_stopped = 1;
    printf("SEARCH_STATUS %s\n", g_stopped ? "timeout" : "complete");
}
