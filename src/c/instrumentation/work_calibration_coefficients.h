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
	= "4cdda3bb1a52eaa2a22117861dd8fbc3"
	"ffab806590694877f07ca3973799093e";
static const double	g_work_intercept = 0x1.b2a9c76ff8c06p-19;
static const double	g_work_coefficients[WORK_COUNT] = {
[WORK_SETUP_CELL] = 0x1.26e695af9273dp-22,
[WORK_SETUP_CACHE_SLOT] = 0x0.0p+0,
[WORK_CACHE_STATE_COPY] = 0x1.04b1a0eec3a04p-29,
[WORK_CACHE_PAIR_COPY] = 0x1.f82c67c30caf0p-29,
[WORK_CACHE_PAIR_COPY_CALL] = 0x1.d8f67b23c802dp-31,
[WORK_CACHE_BUILD_CANDIDATE] = 0x1.cac71c77bcda3p-27,
[WORK_COMPACT_CHECK] = 0x1.90edaaff06963p-29,
[WORK_COMPACT_MOVE] = 0x1.cac22c3316655p-31,
[WORK_TRANSITION_COMPARE] = 0x1.dc84a765c4b1dp-31,
[WORK_TRANSITION_SHIFT] = 0x1.349f10879a444p-30,
[WORK_LINE_COPY] = 0x0.0p+0,
[WORK_LINE_SCORE] = 0x0.0p+0,
[WORK_LINE_SCORE_VALUE] = 0x0.0p+0,
[WORK_LINE_COMPARE] = 0x0.0p+0,
[WORK_LINE_SHIFT] = 0x0.0p+0,
[WORK_BASE_SCORE] = 0x1.4fe466672c8e8p-26,
[WORK_LOOKAHEAD_BLEND] = 0x1.cf9d66b379743p-32,
[WORK_PROPAGATE_DP_UPDATE] = 0x1.c547850728a23p-27,
[WORK_DP_INIT_CALL] = 0x1.020dfa235abc9p-27,
[WORK_DP_INIT_WRITE] = 0x1.f34965ec2a5f0p-33,
[WORK_INDEX_COPY_CALL] = 0x1.2998d9399c4e0p-30,
[WORK_INDEX_COPY_PAIR] = 0x1.46c2d6529dfc7p-33,
[WORK_DP_CANDIDATE_CHECK] = 0x1.f0244c2018375p-29,
[WORK_ASSIGNMENT] = 0x1.bb0e27b543f45p-24,
[WORK_DOMAIN_INVALIDATION] = 0x1.782a32b8c3fc5p-30,
[WORK_NODE_COPY] = 0x0.0p+0,
[WORK_LOOKAHEAD_SCAN] = 0x0.0p+0,
[WORK_SOLUTION_COPY] = 0x1.9a13cc5ad5d36p-21,
[WORK_PROVISIONAL_SOLUTION_ROLLBACK] = 0x0.0p+0,
[WORK_RESCORE_SCAN] = 0x1.15897b1eea40ep-29,
[WORK_RESUME_SCAN] = 0x0.0p+0,
[WORK_REL_ENTROPY_VALUE] = 0x1.2e7899bbe3871p-26,
[WORK_DOMAIN_SCAN] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_CALL] = 0x1.d713e66858378p-28,
[WORK_CONSTRAINT_CHECK_CELL] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_UNSET_CELL] = 0x1.abc3c61164095p-27,
[WORK_DIRTY_CONSTRAINT_ENTRY] = 0x1.535636e51fa69p-27,
[WORK_DIRTY_CONSTRAINT_ENQUEUE] = 0x1.640399b87731ap-23,
[WORK_DOMAIN_INVALIDATION_ATTEMPT] = 0x1.502dcf1ba6c6ap-25,
[WORK_CELL_BOUND_SKIP] = 0x0.0p+0,
[WORK_CACHE_BUILD_CELL_SCAN] = 0x0.0p+0,
[WORK_CACHE_NEXT_SCAN] = 0x0.0p+0,
[WORK_CACHE_RESUME_SCAN] = 0x0.0p+0,
[WORK_NEXT_VALUE_SCAN] = 0x0.0p+0,
[WORK_PRUNE_LINE_SCAN] = 0x0.0p+0,
[WORK_DP_PREFIX_CANDIDATE_SCAN] = 0x1.23ecaf0aee10cp-28,
[WORK_DP_SUFFIX_CANDIDATE_SCAN] = 0x1.fab68edc06d5ap-29,
[WORK_DP_PRUNE_VALUE_SCAN] = 0x0.0p+0,
};

#endif
