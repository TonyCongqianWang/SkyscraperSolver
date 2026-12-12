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
	= "ced26d79b812cbff9f71f692fc488deb"
	"540a6b31b7312bcbb724eaec51ed40d8";
static const double	g_work_intercept = 0x1.079eeba7cb206p-11;
static const double	g_work_coefficients[WORK_COUNT] = {
[WORK_SETUP_CELL] = 0x1.938f1b006c9bap-18,
[WORK_SETUP_CACHE_SLOT] = 0x0.0p+0,
[WORK_CACHE_STATE_COPY] = 0x0.0p+0,
[WORK_CACHE_PAIR_COPY] = 0x1.104cac01e64b8p-29,
[WORK_CACHE_PAIR_COPY_CALL] = 0x0.0p+0,
[WORK_CACHE_BUILD_CANDIDATE] = 0x1.bea42601198a6p-18,
[WORK_COMPACT_CHECK] = 0x1.116922c26db97p-32,
[WORK_COMPACT_MOVE] = 0x1.b846904b5fe6cp-34,
[WORK_TRANSITION_COMPARE] = 0x1.bc52977bc2e87p-29,
[WORK_TRANSITION_SHIFT] = 0x0.0p+0,
[WORK_LINE_COPY] = 0x0.0p+0,
[WORK_LINE_SCORE] = 0x0.0p+0,
[WORK_LINE_SCORE_VALUE] = 0x0.0p+0,
[WORK_LINE_COMPARE] = 0x0.0p+0,
[WORK_LINE_SHIFT] = 0x0.0p+0,
[WORK_BASE_SCORE] = 0x1.878cb840ce31fp-27,
[WORK_LOOKAHEAD_BLEND] = 0x1.0a9ca9ff99158p-27,
[WORK_PROPAGATE_DP_UPDATE] = 0x1.425771443b4d0p-26,
[WORK_DP_INIT_CALL] = 0x1.3ce7ad68d1de4p-25,
[WORK_DP_INIT_WRITE] = 0x1.500146d588e6fp-27,
[WORK_INDEX_COPY_CALL] = 0x1.99edfc1beffa1p-27,
[WORK_INDEX_COPY_PAIR] = 0x1.f3398dfd565cep-29,
[WORK_DP_CANDIDATE_CHECK] = 0x1.299b11720fc3dp-27,
[WORK_ASSIGNMENT] = 0x1.830a9573a99a5p-24,
[WORK_DOMAIN_INVALIDATION] = 0x1.4685eef9b33d1p-26,
[WORK_NODE_COPY] = 0x1.bf52ca26265bdp-28,
[WORK_LOOKAHEAD_SCAN] = 0x1.3d542983a4675p-27,
[WORK_SOLUTION_COPY] = 0x0.0p+0,
[WORK_PROVISIONAL_SOLUTION_ROLLBACK] = 0x0.0p+0,
[WORK_RESCORE_SCAN] = 0x1.23b22347505adp-29,
[WORK_RESUME_SCAN] = 0x0.0p+0,
[WORK_REL_ENTROPY_VALUE] = 0x1.3901ceddca5fbp-28,
[WORK_DOMAIN_SCAN] = 0x0.0p+0,
[WORK_CONSTRAINT_CHECK_CALL] = 0x1.8f202d117609ep-30,
[WORK_CONSTRAINT_CHECK_CELL] = 0x1.d2456843ac1d6p-28,
[WORK_CONSTRAINT_CHECK_UNSET_CELL] = 0x0.0p+0,
[WORK_DIRTY_CONSTRAINT_ENTRY] = 0x1.8ed3fd5fe33bap-30,
[WORK_DIRTY_CONSTRAINT_ENQUEUE] = 0x1.66460a12b6a0cp-27,
[WORK_DOMAIN_INVALIDATION_ATTEMPT] = 0x1.01c244481e663p-25,
[WORK_CELL_BOUND_SKIP] = 0x0.0p+0,
[WORK_CACHE_BUILD_CELL_SCAN] = 0x1.f0054fc44f855p-20,
[WORK_CACHE_NEXT_SCAN] = 0x0.0p+0,
[WORK_CACHE_RESUME_SCAN] = 0x0.0p+0,
[WORK_NEXT_VALUE_SCAN] = 0x0.0p+0,
[WORK_PRUNE_LINE_SCAN] = 0x0.0p+0,
[WORK_DP_PREFIX_CANDIDATE_SCAN] = 0x1.d55ef2bc3b629p-30,
[WORK_DP_SUFFIX_CANDIDATE_SCAN] = 0x1.cb009a6035cdcp-30,
[WORK_DP_PRUNE_VALUE_SCAN] = 0x1.996263d7f80e3p-35,
};

#endif
