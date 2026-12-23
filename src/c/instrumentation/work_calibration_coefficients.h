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

_Static_assert(WORK_COUNT == 44, "Work counter schema mismatch");

/* SHA-256 of the model file (--work-model-sha256). */
static const char	g_work_model_sha256[]
	= "06bb0d9accabf82d54ae7a64cf026207"
	"773642f9b107c425da5899bef531c531";
static const double	g_work_intercept = 0x1.3bd9f35380093p-18;
static const double	g_work_coefficients[WORK_COUNT] = {
[WORK_SETUP_CELL] = 0x1.00145245e830bp-22,
[WORK_SETUP_CACHE_SLOT] = 0x0.0p+0,
[WORK_CACHE_STATE_COPY] = 0x1.96136a12cdca3p-23,
[WORK_CACHE_PAIR_COPY] = 0x1.d08c0138df150p-30,
[WORK_CACHE_PAIR_COPY_CALL] = 0x1.31cd2c4f00e7ap-22,
[WORK_CACHE_BUILD_CANDIDATE] = 0x1.45a8b917f2051p-29,
[WORK_COMPACT_CHECK] = 0x0.0p+0,
[WORK_COMPACT_MOVE] = 0x0.0p+0,
[WORK_TRANSITION_COMPARE] = 0x1.610999dc3048ap-30,
[WORK_TRANSITION_SHIFT] = 0x1.10209fa7f004bp-30,
[WORK_LINE_COPY] = 0x0.0p+0,
[WORK_LINE_SCORE] = 0x0.0p+0,
[WORK_LINE_SCORE_VALUE] = 0x0.0p+0,
[WORK_LINE_COMPARE] = 0x0.0p+0,
[WORK_LINE_SHIFT] = 0x0.0p+0,
[WORK_BASE_SCORE] = 0x1.7ca910555443ep-26,
[WORK_PROPAGATE_DP_UPDATE] = 0x1.9d435b6c8c012p-26,
[WORK_DP_INIT_CALL] = 0x0.0p+0,
[WORK_DP_INIT_WRITE] = 0x0.0p+0,
[WORK_INDEX_COPY_CALL] = 0x0.0p+0,
[WORK_INDEX_COPY_PAIR] = 0x0.0p+0,
[WORK_DP_CANDIDATE_CHECK] = 0x1.0026df697360ep-27,
[WORK_ASSIGNMENT] = 0x1.f67e8ab9de696p-24,
[WORK_DOMAIN_INVALIDATION] = 0x1.af308cfff376ep-28,
[WORK_NODE_COPY] = 0x1.83412bcc2f916p-20,
[WORK_PROBE_SCAN] = 0x1.3867458b93244p-26,
[WORK_SOLUTION_COPY] = 0x0.0p+0,
[WORK_REL_ENTROPY_VALUE] = 0x1.480cb4afcd924p-27,
[WORK_DOMAIN_SCAN] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_CALL] = 0x1.b114ed11265a5p-26,
[WORK_CONSTRAINT_CHECK_CELL] = 0x1.df7f75d5ff813p-30,
[WORK_CONSTRAINT_CHECK_UNSET_CELL] = 0x1.034230042a26ep-29,
[WORK_DIRTY_CONSTRAINT_ENTRY] = 0x1.24de74b7428eep-28,
[WORK_DIRTY_CONSTRAINT_ENQUEUE] = 0x1.41f2c3d75fc6ap-26,
[WORK_DOMAIN_INVALIDATION_ATTEMPT] = 0x1.53f0e9f5477d5p-26,
[WORK_CELL_BOUND_SKIP] = 0x0.0p+0,
[WORK_CACHE_BUILD_CELL_SCAN] = 0x0.0p+0,
[WORK_CACHE_NEXT_SCAN] = 0x0.0p+0,
[WORK_CACHE_RESUME_SCAN] = 0x0.0p+0,
[WORK_NEXT_VALUE_SCAN] = 0x0.0p+0,
[WORK_PRUNE_LINE_SCAN] = 0x0.0p+0,
[WORK_DP_PREFIX_CANDIDATE_SCAN] = 0x1.5a49cdff809edp-29,
[WORK_DP_SUFFIX_CANDIDATE_SCAN] = 0x1.302ef74b7a2fep-29,
[WORK_DP_PRUNE_VALUE_SCAN] = 0x1.5755909e44b79p-28,
};

#endif
