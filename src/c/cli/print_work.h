/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_work.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRINT_WORK_H
# define PRINT_WORK_H
# include "work_instrumentation.h"

/*
** WORK_COUNTERS (and, in micro-timing builds, WORK_MICRO) lines of the
** instrumented CLI. Prints nothing in builds without work counters. Always uses
** stdio, and flushes to keep its place among text that is written directly.
*/
void	print_work_counters(const t_work_state *work,
			unsigned long long solutions, unsigned long long nodes);

#endif
