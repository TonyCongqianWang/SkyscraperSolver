/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_calibration_coefficients.h                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

/*
** Generated from the work model by
** skyscraper_tools.calibration.generate_work_calibration_header.
** Do not edit: change the model and run make generate.
*/

#ifndef WORK_CALIBRATION_COEFFICIENTS_H
# define WORK_CALIBRATION_COEFFICIENTS_H
# include "work_instrumentation.h"

_Static_assert(WORK_COUNT == 48, "Work counter schema mismatch");

/* SHA-256 of the model file (--work-model-sha256). */
static const char	g_work_model_sha256[]
	= "ca831b381a20796fb66b0e8d9e7b0e61"
	"546f62b1fda58362eec73ae4b4c0235d";
static const double	g_work_intercept = 0x1.7f0fddee4ea74p-17;
static const double	g_work_coefficients[WORK_COUNT] = {
[WORK_SETUP_CELL] = 0x0.0p+0,
[WORK_SETUP_CACHE_SLOT] = 0x0.0p+0,
[WORK_CACHE_STATE_COPY] = 0x1.05face1fab3efp-32,
[WORK_CACHE_PAIR_COPY] = 0x1.edb9a8ea3b42ap-29,
[WORK_CACHE_PAIR_COPY_CALL] = 0x1.c62a362a575bdp-34,
[WORK_CACHE_BUILD_CANDIDATE] = 0x1.70db42b59355ep-23,
[WORK_COMPACT_CHECK] = 0x1.f73b6872310e2p-31,
[WORK_COMPACT_MOVE] = 0x1.1e31c8d44e540p-32,
[WORK_TRANSITION_COMPARE] = 0x1.daeb4362d6ebap-30,
[WORK_TRANSITION_SHIFT] = 0x1.dfc873d82e1b5p-31,
[WORK_LINE_COPY] = 0x0.0p+0,
[WORK_LINE_SCORE] = 0x0.0p+0,
[WORK_LINE_SCORE_VALUE] = 0x0.0p+0,
[WORK_LINE_COMPARE] = 0x0.0p+0,
[WORK_LINE_SHIFT] = 0x0.0p+0,
[WORK_BASE_SCORE] = 0x1.d73d0b15f89c2p-27,
[WORK_LOOKAHEAD_BLEND] = 0x1.051797fb75d36p-27,
[WORK_PROPAGATE_DP_UPDATE] = 0x1.406c23e394f21p-27,
[WORK_DP_INIT_CALL] = 0x1.9faf853f4b550p-26,
[WORK_DP_INIT_WRITE] = 0x1.123f6f658b182p-30,
[WORK_INDEX_COPY_CALL] = 0x1.16459439db6a7p-28,
[WORK_INDEX_COPY_PAIR] = 0x1.0ac15da403b7fp-31,
[WORK_DP_CANDIDATE_CHECK] = 0x1.1fda0c660479ap-28,
[WORK_ASSIGNMENT] = 0x0.0p+0,
[WORK_DOMAIN_INVALIDATION] = 0x1.103aa900c89ebp-31,
[WORK_NODE_COPY] = 0x1.76a30996a6b91p-28,
[WORK_LOOKAHEAD_SCAN] = 0x0.0p+0,
[WORK_SOLUTION_COPY] = 0x0.0p+0,
[WORK_PROVISIONAL_SOLUTION_ROLLBACK] = 0x0.0p+0,
[WORK_RESCORE_SCAN] = 0x1.8e7adaab6a127p-29,
[WORK_RESUME_SCAN] = 0x0.0p+0,
[WORK_REL_ENTROPY_VALUE] = 0x1.ce1fbd0451a26p-28,
[WORK_DOMAIN_SCAN] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_CALL] = 0x1.9a9de187ad11bp-26,
[WORK_CONSTRAINT_CHECK_CELL] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_UNSET_CELL] = 0x1.c17a32ac9afedp-31,
[WORK_DIRTY_CONSTRAINT_ENTRY] = 0x1.131811561b4dap-25,
[WORK_DIRTY_CONSTRAINT_ENQUEUE] = 0x1.14b99aaa0af06p-22,
[WORK_DOMAIN_INVALIDATION_ATTEMPT] = 0x1.134617ab5fc75p-22,
[WORK_CELL_BOUND_SKIP] = 0x0.0p+0,
[WORK_CACHE_BUILD_CELL_SCAN] = 0x1.418734425c822p-24,
[WORK_CACHE_NEXT_SCAN] = 0x0.0p+0,
[WORK_CACHE_RESUME_SCAN] = 0x0.0p+0,
[WORK_NEXT_VALUE_SCAN] = 0x0.0p+0,
[WORK_PRUNE_LINE_SCAN] = 0x0.0p+0,
[WORK_DP_PREFIX_CANDIDATE_SCAN] = 0x1.1041219cf3ca5p-28,
[WORK_DP_SUFFIX_CANDIDATE_SCAN] = 0x1.0085aa614f750p-28,
[WORK_DP_PRUNE_VALUE_SCAN] = 0x0.0p+0,
};

#endif
