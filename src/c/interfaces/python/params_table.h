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
    {"SEL_FAILURE_WEIGHT_LE7", 0, 0.0, 1.0, offsetof(t_solver_params, sel_failure_weight_le7)},
    {"SEL_FAILURE_WEIGHT_S8", 0, 0.0, 1.0, offsetof(t_solver_params, sel_failure_weight_s8)},
    {"SEL_FAILURE_WEIGHT_S9", 0, 0.0, 1.0, offsetof(t_solver_params, sel_failure_weight_s9)},
    {"SEL_CLUE_WEIGHT", 0, 0.0, 1.0, offsetof(t_solver_params, sel_clue_weight)},
    {"SEL_DISTANCE_WEIGHT", 0, 0.0, 4.0, offsetof(t_solver_params, sel_distance_weight)},
    {"CHECK_WAIT_CLUE", 1, 2, 10, offsetof(t_solver_params, check_wait_clue)},
    {"SEARCH_RESTART_NODES", 1, 10, 1000000, offsetof(t_solver_params, search_restart_nodes)},
    {"SEARCH_RESTART_LEVELS", 1, 0, 20, offsetof(t_solver_params, search_restart_levels)},
};
#endif
