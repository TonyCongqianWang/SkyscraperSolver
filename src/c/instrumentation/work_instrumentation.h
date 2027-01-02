/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation.h                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef WORK_INSTRUMENTATION_H
# define WORK_INSTRUMENTATION_H

/*
** Version 5: also count lines scanned when choosing a hard branch.
**   SETUP_CELL             cells of the root set up
**   CONSTRAINT_CHECK_CALL  visibility walks after trimming hidden cells, and
**                          _CELL the cells in those walks
**   SELECTION_CALL         branches chosen, each in a new node, and _CELL
**                          the size of their puzzles
**   ASSIGNMENT             cells placed
**   DOMAIN_INVALIDATION    digits removed from cells, except by a placement
**   SOLUTION_COPY          solutions stored
**   HARD_SELECTION_LINE    lines scanned for each digit in hard selection
**   SINGLE_SCAN            searches for singles, including failed scans
**   LINE_INSPECTION        lines split before checking either side
*/
typedef enum e_work_counter
{
	WORK_SETUP_CELL,
	WORK_CONSTRAINT_CHECK_CALL,
	WORK_CONSTRAINT_CHECK_CELL,
	WORK_SELECTION_CALL,
	WORK_SELECTION_CELL,
	WORK_ASSIGNMENT,
	WORK_DOMAIN_INVALIDATION,
	WORK_SOLUTION_COPY,
	WORK_HARD_SELECTION_LINE,
	WORK_SINGLE_SCAN,
	WORK_LINE_INSPECTION,
	WORK_COUNT
}	t_work_counter;

/*
** Sampled wall-clock timing of selected operations (WORK_MICRO_TIMING
** builds): every MICRO_PERIOD-th call of an operation in a solve is timed;
** most solves make fewer than 64 selections. Volumes record the paired
** counter's growth over the timed calls.
*/
# define MICRO_PERIOD 8

typedef struct s_work_micro
{
	unsigned long long	starts[WORK_COUNT];
	unsigned long long	calls[WORK_COUNT];
	unsigned long long	samples[WORK_COUNT];
	unsigned long long	ticks[WORK_COUNT];
	unsigned long long	vol_starts[WORK_COUNT];
	unsigned long long	volumes[WORK_COUNT];
	int					active[WORK_COUNT];
	int					clock_failed;
}	t_work_micro;

/*
** The work counters and micro-timing of one solver instance
** (t_solver_state.work), reset by its caller before each solve. Builds
** without WORK_INSTRUMENTED never touch it.
*/
typedef struct s_work_state
{
	unsigned long long	counts[WORK_COUNT];
	t_work_micro		micro;
}	t_work_state;

void				work_micro_begin(t_work_state *work,
						t_work_counter counter);
void				work_micro_end(t_work_state *work, t_work_counter counter);
void				work_micro_reset(t_work_state *work);
void				work_micro_get(const t_work_state *work,
						t_work_counter counter, unsigned long long values[4]);
const char			*work_counter_name(t_work_counter counter);
void				work_reset(t_work_state *work);
void				work_add(t_work_state *work, t_work_counter counter,
						unsigned long long amount);
unsigned long long	work_get(const t_work_state *work, t_work_counter counter);

# if defined(WORK_INSTRUMENTED) && defined(WORK_MICRO_TIMING)

unsigned long long	work_micro_now(t_work_state *work);
void				work_micro_reset_clock(t_work_state *work);
int					work_micro_clock_failed(const t_work_state *work);

# endif

#endif
