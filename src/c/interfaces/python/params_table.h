/* Generated from config/parameters.toml by skyscraper_tools.parameters; do not edit. */
/* Names, types and validity bounds of the native ABI's parameters, in
   index order (sky_parameter_name). Adapter-only. */
#ifndef PARAMS_TABLE_H
#define PARAMS_TABLE_H
#include <stddef.h>
#include "params_struct.h"

static const struct param_entry {
    const char *name;
    int integer;
    double low, high;
    size_t offset;
} param_table[PARAM_COUNT] = {
    {"NUM_SET_WARP_0_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_0_le7)},
    {"NUM_SET_WARP_1_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_1_le7)},
    {"NUM_SET_WARP_2_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_2_le7)},
    {"NUM_SET_WARP_0_S8", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_0_s8)},
    {"NUM_SET_WARP_1_S8", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_1_s8)},
    {"NUM_SET_WARP_2_S8", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_2_s8)},
    {"NUM_SET_WARP_0_S9", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_0_s9)},
    {"NUM_SET_WARP_1_S9", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_1_s9)},
    {"NUM_SET_WARP_2_S9", 0, 0.02, 0.98, offsetof(t_solver_params, num_set_warp_2_s9)},
    {"EFFECTIVE_DEPTH_C0", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_c0)},
    {"EFFECTIVE_DEPTH_CD", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_cd)},
    {"EFFECTIVE_DEPTH_CS", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_cs)},
    {"EFFECTIVE_DEPTH_CDD", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_cdd)},
    {"EFFECTIVE_DEPTH_CDS", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_cds)},
    {"EFFECTIVE_DEPTH_CSS", 0, -8.0, 8.0, offsetof(t_solver_params, effective_depth_css)},
    {"WEIGHT_CELL_CONSTR_RATIO_LE7", 0, 0.35, 0.998, offsetof(t_solver_params, weight_cell_constr_ratio_le7)},
    {"WEIGHT_CELL_CONSTR_RATIO_S8", 0, 0.35, 0.998, offsetof(t_solver_params, weight_cell_constr_ratio_s8)},
    {"WEIGHT_CELL_CONSTR_RATIO_S9", 0, 0.35, 0.998, offsetof(t_solver_params, weight_cell_constr_ratio_s9)},
    {"WEIGHT_TOTAL_SCALE_LE7", 0, 1500, 20000, offsetof(t_solver_params, weight_total_scale_le7)},
    {"WEIGHT_TOTAL_SCALE_S8", 0, 1500, 20000, offsetof(t_solver_params, weight_total_scale_s8)},
    {"WEIGHT_TOTAL_SCALE_S9", 0, 1500, 20000, offsetof(t_solver_params, weight_total_scale_s9)},
    {"SEL_WEIGHT_CELL_CONSTR_RATIO_LE7", 0, 0.0, 1.0, offsetof(t_solver_params, sel_weight_cell_constr_ratio_le7)},
    {"SEL_WEIGHT_CELL_CONSTR_RATIO_S8", 0, 0.0, 1.0, offsetof(t_solver_params, sel_weight_cell_constr_ratio_s8)},
    {"SEL_WEIGHT_CELL_CONSTR_RATIO_S9", 0, 0.0, 1.0, offsetof(t_solver_params, sel_weight_cell_constr_ratio_s9)},
    {"SEL_POWER_CELL_LE7", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_cell_le7)},
    {"SEL_POWER_CELL_S8", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_cell_s8)},
    {"SEL_POWER_CELL_S9", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_cell_s9)},
    {"SEL_POWER_CONSTR_LE7", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_constr_le7)},
    {"SEL_POWER_CONSTR_S8", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_constr_s8)},
    {"SEL_POWER_CONSTR_S9", 0, -3.0, 2.0, offsetof(t_solver_params, sel_power_constr_s9)},
    {"DEPTH_WARP_0_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_0_le7)},
    {"DEPTH_WARP_0_S8", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_0_s8)},
    {"DEPTH_WARP_0_S9", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_0_s9)},
    {"DEPTH_WARP_1_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_1_le7)},
    {"DEPTH_WARP_1_S8", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_1_s8)},
    {"DEPTH_WARP_1_S9", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_1_s9)},
    {"DEPTH_WARP_2_LE7", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_2_le7)},
    {"DEPTH_WARP_2_S8", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_2_s8)},
    {"DEPTH_WARP_2_S9", 0, 0.02, 0.98, offsetof(t_solver_params, depth_warp_2_s9)},
    {"CHECK_MIN_ENTROPY_P00", 1, 0, 2567700, offsetof(t_solver_params, check_min_entropy_p00)},
    {"CHECK_MIN_ENTROPY_P1_64", 1, 0, 2567700, offsetof(t_solver_params, check_min_entropy_p1_64)},
    {"CHECK_MIN_ENTROPY_P25", 1, 0, 2567700, offsetof(t_solver_params, check_min_entropy_p25)},
    {"CHECK_MIN_ENTROPY_P50", 1, 0, 2567700, offsetof(t_solver_params, check_min_entropy_p50)},
    {"CHECK_MIN_ENTROPY_P100", 1, 0, 2567700, offsetof(t_solver_params, check_min_entropy_p100)},
    {"WEIGHT_TOTAL_SCALE_LIN_LE7", 0, -4000, 4000, offsetof(t_solver_params, weight_total_scale_lin_le7)},
    {"WEIGHT_TOTAL_SCALE_QUAD_LE7", 0, -8000, 8000, offsetof(t_solver_params, weight_total_scale_quad_le7)},
    {"MIN_ENTROPY_SCALE_LE7", 0, 0.1, 4.0, offsetof(t_solver_params, min_entropy_scale_le7)},
    {"MIN_ENTROPY_SCALE_LIN_LE7", 0, -1.0, 1.0, offsetof(t_solver_params, min_entropy_scale_lin_le7)},
    {"MIN_ENTROPY_SCALE_QUAD_LE7", 0, -0.5, 0.5, offsetof(t_solver_params, min_entropy_scale_quad_le7)},
    {"MIN_ENTROPY_SCALE_S8", 0, 0.1, 4.0, offsetof(t_solver_params, min_entropy_scale_s8)},
    {"SEL_LINE_ENTROPY_WEIGHT_LE7", 0, -0.2, 0.2, offsetof(t_solver_params, sel_line_entropy_weight_le7)},
    {"SEL_LINE_ENTROPY_WEIGHT_S8", 0, -0.2, 0.2, offsetof(t_solver_params, sel_line_entropy_weight_s8)},
    {"SEL_LINE_ENTROPY_WEIGHT_S9", 0, -0.2, 0.2, offsetof(t_solver_params, sel_line_entropy_weight_s9)},
    {"CP_INTERVAL_MIN_WIDTH", 0, 1.0, 9.0, offsetof(t_solver_params, cp_interval_min_width)},
};
#endif
