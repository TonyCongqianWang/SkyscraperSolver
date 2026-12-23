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
** Version 2: WORK_PROBE_SCAN counts the cells a value-probing run scans; the
** counters of operations that no longer exist are gone.
** Since then the counters of the former candidate cache are never
** incremented. WORK_BASE_SCORE counts cells scored for branching and
** WORK_DP_CANDIDATE_CHECK sets of the exact DP, rows of the interval DP and
** row operations of the line tables.
*/
typedef enum e_work_counter
{
	WORK_SETUP_CELL,
	WORK_SETUP_CACHE_SLOT,
	WORK_CACHE_STATE_COPY,
	WORK_CACHE_PAIR_COPY,
	WORK_CACHE_PAIR_COPY_CALL,
	WORK_CACHE_BUILD_CANDIDATE,
	WORK_COMPACT_CHECK,
	WORK_COMPACT_MOVE,
	WORK_TRANSITION_COMPARE,
	WORK_TRANSITION_SHIFT,
	WORK_LINE_COPY,
	WORK_LINE_SCORE,
	WORK_LINE_SCORE_VALUE,
	WORK_LINE_COMPARE,
	WORK_LINE_SHIFT,
	WORK_BASE_SCORE,
	WORK_PROPAGATE_DP_UPDATE,
	WORK_DP_INIT_CALL,
	WORK_DP_INIT_WRITE,
	WORK_INDEX_COPY_CALL,
	WORK_INDEX_COPY_PAIR,
	WORK_DP_CANDIDATE_CHECK,
	WORK_ASSIGNMENT,
	WORK_DOMAIN_INVALIDATION,
	WORK_NODE_COPY,
	WORK_PROBE_SCAN,
	WORK_SOLUTION_COPY,
	WORK_REL_ENTROPY_VALUE,
	WORK_DOMAIN_SCAN,
	WORK_CONSTRAINT_CHECK_CALL,
	WORK_CONSTRAINT_CHECK_CELL,
	WORK_CONSTRAINT_CHECK_UNSET_CELL,
	WORK_DIRTY_CONSTRAINT_ENTRY,
	WORK_DIRTY_CONSTRAINT_ENQUEUE,
	WORK_DOMAIN_INVALIDATION_ATTEMPT,
	WORK_CELL_BOUND_SKIP,
	WORK_CACHE_BUILD_CELL_SCAN,
	WORK_CACHE_NEXT_SCAN,
	WORK_CACHE_RESUME_SCAN,
	WORK_NEXT_VALUE_SCAN,
	WORK_PRUNE_LINE_SCAN,
	WORK_DP_PREFIX_CANDIDATE_SCAN,
	WORK_DP_SUFFIX_CANDIDATE_SCAN,
	WORK_DP_PRUNE_VALUE_SCAN,
	WORK_COUNT
}	t_work_counter;

/*
** Sampled CPU timing of selected operations (WORK_MICRO_TIMING builds): every
** 64th call of an operation is timed; volumes record the paired counter's
** growth over the timed calls.
*/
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
void				work_dp_init(t_work_state *work, int size);
void				work_reset(t_work_state *work);
void				work_add(t_work_state *work, t_work_counter counter,
						unsigned long long amount);
void				work_sort_shift(t_work_state *work, t_work_counter compare,
						t_work_counter shift);
unsigned long long	work_get(const t_work_state *work, t_work_counter counter);

# if defined(WORK_INSTRUMENTED) && defined(WORK_MICRO_TIMING)

unsigned long long	work_micro_now(t_work_state *work);
void				work_micro_reset_clock(t_work_state *work);
int					work_micro_clock_failed(const t_work_state *work);

# endif

#endif
