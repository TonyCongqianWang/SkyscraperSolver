import math
import re
# PARAM_METADATA maps each SPSA parameter to (name, min_val, max_val, default_val, type, perturb_scale)
# Bounds and defaults are physical values. perturb_scale is a fraction of the
# parameter's range in tuning coordinates (see PARAM_SCALES below).
PARAM_METADATA = [
    ('SEL_PERIOD_SCALE_LE7', 0.0, 16.0, 0.717854748945621, float, 1.0),
    ('SEL_PERIOD_SCALE_S8', 0.0, 16.0, 0.460465376549606, float, 1.0),
    ('SEL_PERIOD_SCALE_S9', 0.0, 16.0, 2.18955552694571, float, 1.0),
    ('SEL_CACHE_COMPACT_PERIOD_LE7', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_COMPACT_PERIOD_S8', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_COMPACT_PERIOD_S9', 0.0, 16.0, 0.28, float, 1.0),
    ('SEL_CACHE_RESCORE_PERIOD_LE7', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_RESCORE_PERIOD_S8', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_RESCORE_PERIOD_S9', 0.0, 16.0, 3.63998285536548, float, 1.0),
    ('SEL_CACHE_BLEND_PERIOD_LE7', 0.0, 16.0, 2.92, float, 1.0),
    ('SEL_CACHE_BLEND_PERIOD_S8', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_BLEND_PERIOD_S9', 0.0, 16.0, 4.34955552694571, float, 1.0),
    ('SEL_CACHE_SORT_PERIOD_LE7', 0.0, 16.0, 1, float, 1.0),
    ('SEL_CACHE_SORT_PERIOD_S8', 0.0, 16.0, 0.28874460247937, float, 1.0),
    ('SEL_CACHE_SORT_PERIOD_S9', 0.0, 16.0, 2.42085465683955, float, 1.0),
    ('NUM_SET_WARP_0_LE7', 0.05, 0.95, 0.320713854810212, float, 0.2),
    ('NUM_SET_WARP_1_LE7', 0.05, 0.95, 0.569910391107659, float, 0.2),
    ('NUM_SET_WARP_2_LE7', 0.05, 0.95, 0.7608, float, 0.2),
    ('NUM_SET_WARP_0_S8', 0.05, 0.95, 0.325415000077878, float, 0.2),
    ('NUM_SET_WARP_1_S8', 0.05, 0.95, 0.510840585661338, float, 0.2),
    ('NUM_SET_WARP_2_S8', 0.05, 0.95, 0.763166140691596, float, 0.2),
    ('NUM_SET_WARP_0_S9', 0.05, 0.95, 0.315378275444035, float, 0.2),
    ('NUM_SET_WARP_1_S9', 0.05, 0.95, 0.497729380441389, float, 0.2),
    ('NUM_SET_WARP_2_S9', 0.05, 0.95, 0.722788348698254, float, 0.2),
    ('EFFECTIVE_DEPTH_C0', -2.0, 2.0, 0.645826937228302, float, 0.1),
    ('EFFECTIVE_DEPTH_CD', -2.0, 2.0, 0.178645012010973, float, 0.1),
    ('EFFECTIVE_DEPTH_CS', -2.0, 2.0, -0.0177085622373873, float, 0.1),
    ('EFFECTIVE_DEPTH_CDD', -2.0, 2.0, 0.0909922247554113, float, 0.1),
    ('EFFECTIVE_DEPTH_CDS', -2.0, 2.0, 0.00919437562644861, float, 0.1),
    ('EFFECTIVE_DEPTH_CSS', -2.0, 2.0, 0.0830945144213987, float, 0.1),
    ('WEIGHT_CELL_CONSTR_RATIO_LE7', 0.35, 0.85, 0.808959544502402, float, 0.7),
    ('WEIGHT_CELL_CONSTR_RATIO_S8', 0.35, 0.85, 0.763479276293019, float, 0.7),
    ('WEIGHT_CELL_CONSTR_RATIO_S9', 0.35, 0.85, 0.568871057064263, float, 0.7),
    ('WEIGHT_TOTAL_SCALE_LE7', 1500, 20000, 3828.87873622202, float, 0.475),
    ('WEIGHT_TOTAL_SCALE_S8', 1500, 20000, 3271.81700001973, float, 0.475),
    ('WEIGHT_TOTAL_SCALE_S9', 1500, 20000, 2600.29109607014, float, 0.475),
    ('SEL_WEIGHT_CELL_CONSTR_RATIO_LE7', 0.0, 1.0, 0.00383971368807196, float, 0.2),
    ('SEL_WEIGHT_CELL_CONSTR_RATIO_S8', 0.0, 1.0, 0.00541396129648818, float, 0.2),
    ('SEL_WEIGHT_CELL_CONSTR_RATIO_S9', 0.0, 1.0, 0, float, 0.2),
    ('SEL_POWER_CELL_LE7', -1.6, 0.5, -0.514585050272142, float, 0.02),
    ('SEL_POWER_CELL_S8', -1.6, 0.5, -0.520492073448922, float, 0.02),
    ('SEL_POWER_CELL_S9', -1.6, 0.5, -0.528872875630353, float, 0.02),
    ('SEL_POWER_CONSTR_LE7', -1.6, 0.5, -0.529958317159822, float, 0.02),
    ('SEL_POWER_CONSTR_S8', -1.6, 0.5, -0.514104871943858, float, 0.02),
    ('SEL_POWER_CONSTR_S9', -1.6, 0.5, -0.525930578342663, float, 0.02),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_LE7', 0.0, 1.0, 0.47481659218091, float, 0.05),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S8', 0.0, 1.0, 0.46903140266231, float, 0.05),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S9', 0.0, 1.0, 0.466298256215008, float, 0.05),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT1_LE7', 0.0, 1.0, 0.756515516768868, float, 0.05),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S8', 0.0, 1.0, 0.745953618514333, float, 0.05),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S9', 0.0, 1.0, 0.758158264253868, float, 0.05),
    ('LOOKAHEAD_ENTROPY_WEIGHT_LE7', 0.0, 0.2, 0.0279402849932357, float, 1.0),
    ('LOOKAHEAD_ENTROPY_WEIGHT_S8', 0.0, 0.2, 0.0254757117485705, float, 1.0),
    ('LOOKAHEAD_ENTROPY_WEIGHT_S9', 0.0, 0.2, 0.0257846393682045, float, 1.0),
    ('DEPTH_WARP_0_LE7', 0.05, 0.95, 0.225186145189788, float, 0.2),
    ('DEPTH_WARP_0_S8', 0.05, 0.95, 0.229398067132265, float, 0.2),
    ('DEPTH_WARP_0_S9', 0.05, 0.95, 0.276579260671076, float, 0.2),
    ('DEPTH_WARP_1_LE7', 0.05, 0.95, 0.5054, float, 0.2),
    ('DEPTH_WARP_1_S8', 0.05, 0.95, 0.500704256010078, float, 0.2),
    ('DEPTH_WARP_1_S9', 0.05, 0.95, 0.524816081343754, float, 0.2),
    ('DEPTH_WARP_2_LE7', 0.05, 0.95, 0.7716, float, 0.2),
    ('DEPTH_WARP_2_S8', 0.05, 0.95, 0.74984734606579, float, 0.2),
    ('DEPTH_WARP_2_S9', 0.05, 0.95, 0.760574690864289, float, 0.2),
    ('SEL_PERIOD_COEF_SQRT', 0.0, 15000.0, 4721.31265435425, float, 0.3),
    ('SEL_PERIOD_COEF_INV', 0.0, 50000.0, 28410.3821602732, float, 0.3),
    ('SCHED_LOCAL_WEIGHT', 0.0, 8.0, 0.354363046427939, float, 0.4),
    ('PERIOD_MATRIX_CONSTR_CONSTR', 0.0, 20.0, 1.72085422688927, float, 0.4),
    ('PERIOD_MATRIX_CONSTR_D1', 0.0, 20.0, 1.57925255147189, float, 0.4),
    ('PERIOD_MATRIX_CONSTR_D3', 0.0, 20.0, 0.25, float, 0.4),
    ('PERIOD_MATRIX_D1_CONSTR', 0.0, 20.0, 2.14893221638841, float, 0.4),
    ('PERIOD_MATRIX_D1_D1', 0.0, 20.0, 5.85893221638841, float, 0.4),
    ('PERIOD_MATRIX_D1_D3', 0.0, 20.0, 0.25, float, 0.4),
    ('PERIOD_MATRIX_D3_CONSTR', 0.0, 20.0, 0.25, float, 0.4),
    ('PERIOD_MATRIX_D3_D1', 0.0, 20.0, 0.25, float, 0.4),
    ('PERIOD_MATRIX_D3_D3', 0.0, 20.0, 6.0, float, 0.4),
    ('PRUNE_MIN_ENTROPY_LA_PROP_CONT_P00', 0, 2567700, 260385, int, 0.095),
    ('LOOKAHEAD_CONTINUE_SLOPE_P00', 0.0, 5.0, 0.351410574740393, float, 1.0),
    ('PERIOD_COEF_SCALE_P00', 2.5, 12500, 684.70484920117, float, 0.5),
    ('PERIOD_COEF_UNSET_P00', 0, 75, 18.6251636036246, float, 0.285),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P00', 0.0, 1.0, 0.160022556709541, float, 0.2),
    ('CONSTR_LOCAL_MAX_ENTROPY_P00', 0.0, 1.0, 0.802378309576188, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P00', 0.0, 1.0, 0.0332948821270395, float, 0.2),
    ('LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P00', 0.0, 1.0, 0.899518766395694, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_CONT_P1_64', 0, 2567700, 288680, int, 0.095),
    ('PRUNE_MIN_ENTROPY_LA_PROP_CONT_P25', 0, 2567700, 400824, int, 0.095),
    ('PRUNE_MIN_ENTROPY_LA_PROP_CONT_P50', 0, 2567700, 401646, int, 0.095),
    ('PRUNE_MIN_ENTROPY_LA_PROP_CONT_P100', 0, 2567700, 787995, int, 0.095),
    ('LOOKAHEAD_CONTINUE_SLOPE_P1_64', 0.0, 5.0, 0.0538907591558944, float, 1.0),
    ('LOOKAHEAD_CONTINUE_SLOPE_P25', 0.0, 5.0, 0.935173383645965, float, 1.0),
    ('LOOKAHEAD_CONTINUE_SLOPE_P50', 0.0, 5.0, 0.938382431450987, float, 1.0),
    ('LOOKAHEAD_CONTINUE_SLOPE_P100', 0.0, 5.0, 0.631970255458018, float, 1.0),
    ('PERIOD_COEF_SCALE_P1_64', 2.5, 12500, 74.0743375621969, float, 0.5),
    ('PERIOD_COEF_SCALE_P25', 2.5, 12500, 263.771574760334, float, 0.5),
    ('PERIOD_COEF_SCALE_P50', 2.5, 12500, 1267.17832670401, float, 0.5),
    ('PERIOD_COEF_SCALE_P100', 2.5, 12500, 88.2732288793321, float, 0.5),
    ('PERIOD_COEF_UNSET_P1_64', 0, 75, 9.0354720610866, float, 0.285),
    ('PERIOD_COEF_UNSET_P25', 0, 75, 14.9390554994677, float, 0.285),
    ('PERIOD_COEF_UNSET_P50', 0, 75, 13.8453910792825, float, 0.285),
    ('PERIOD_COEF_UNSET_P100', 0, 75, 11.097448220475, float, 0.285),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P1_64', 0.0, 1.0, 0.0476625319967855, float, 0.2),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P25', 0.0, 1.0, 0.0873667486587665, float, 0.2),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P50', 0.0, 1.0, 0.135195562099644, float, 0.2),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P100', 0.0, 1.0, 0.150164297230049, float, 0.2),
    ('CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.0, 1.0, 0.914080364885696, float, 0.2),
    ('CONSTR_LOCAL_MAX_ENTROPY_P25', 0.0, 1.0, 0.998046223518977, float, 0.2),
    ('CONSTR_LOCAL_MAX_ENTROPY_P50', 0.0, 1.0, 0.953311879066995, float, 0.2),
    ('CONSTR_LOCAL_MAX_ENTROPY_P100', 0.0, 1.0, 0.909440652722879, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P1_64', 0.0, 1.0, 0.0230466853437886, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P25', 0.0, 1.0, 0.183269656371061, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P50', 0.0, 1.0, 0.181939779696888, float, 0.2),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P100', 0.0, 1.0, 0.016965012716658, float, 0.2),
    ('LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.0, 1.0, 0.757287468419954, float, 0.2),
    ('LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P25', 0.0, 1.0, 0.97520791348395, float, 0.2),
    ('LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P50', 0.0, 1.0, 0.975623507068709, float, 0.2),
    ('LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P100', 0.0, 1.0, 0.771890712726711, float, 0.2),
    ('PRUNE_MIN_ENTROPY_CONSTR_P00', 0, 2567700, 308466, int, 0.1),
    ('PRUNE_MIN_ENTROPY_CONSTR_P1_64', 0, 2567700, 339278, int, 0.1),
    ('PRUNE_MIN_ENTROPY_CONSTR_P25', 0, 2567700, 176128, int, 0.1),
    ('PRUNE_MIN_ENTROPY_CONSTR_P50', 0, 2567700, 160722, int, 0.1),
    ('PRUNE_MIN_ENTROPY_CONSTR_P100', 0, 2567700, 308466, int, 0.1),
    ('PRUNE_MIN_ENTROPY_D1_P00', 0, 2567700, 134740, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D1_P1_64', 0, 2567700, 172699, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D1_P25', 0, 2567700, 215026, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D1_P50', 0, 2567700, 221876, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D1_P100', 0, 2567700, 494291, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D3_P00', 0, 2567700, 151403, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D3_P1_64', 0, 2567700, 192139, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D3_P25', 0, 2567700, 206882, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D3_P50', 0, 2567700, 221585, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_D3_P100', 0, 2567700, 506788, int, 0.0475),
    ('PRUNE_MIN_ENTROPY_LA_PROP_GRID_P00', 0, 2567700, 661595, int, 0.1),
    ('PRUNE_MIN_ENTROPY_LA_PROP_GRID_P1_64', 0, 2567700, 661282, int, 0.1),
    ('PRUNE_MIN_ENTROPY_LA_PROP_GRID_P25', 0, 2567700, 666704, int, 0.1),
    ('PRUNE_MIN_ENTROPY_LA_PROP_GRID_P50', 0, 2567700, 666016, int, 0.1),
    ('PRUNE_MIN_ENTROPY_LA_PROP_GRID_P100', 0, 2567700, 640722, int, 0.1),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P00', 0, 2567700, 261339, int, 0.095),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P1_64', 0, 2567700, 277707, int, 0.095),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P25', 0, 2567700, 389851, int, 0.095),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P50', 0, 2567700, 404986, int, 0.095),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P100', 0, 2567700, 787995, int, 0.095),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P00', 0, 2567700, 292535, int, 0.1),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P1_64', 0, 2567700, 308669, int, 0.1),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P25', 0, 2567700, 160519, int, 0.1),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P50', 0, 2567700, 160519, int, 0.1),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P100', 0, 2567700, 308669, int, 0.1),
    ('MAIN_CONTINUE_SLOPE_P00', 0.0, 5.0, 0.889265606200865, float, 1.0),
    ('MAIN_CONTINUE_SLOPE_P1_64', 0.0, 5.0, 0.0985123184855351, float, 1.0),
    ('MAIN_CONTINUE_SLOPE_P25', 0.0, 5.0, 0.720031371061776, float, 1.0),
    ('MAIN_CONTINUE_SLOPE_P50', 0.0, 5.0, 1.36366180598286, float, 1.0),
    ('MAIN_CONTINUE_SLOPE_P100', 0.0, 5.0, 0.631970255458018, float, 1.0),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P00', 0.0, 1.0, 0.0527163797286137, float, 0.2),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P1_64', 0.0, 1.0, 0.0460770236820048, float, 0.2),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P25', 0.0, 1.0, 0.14899642530946, float, 0.2),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P50', 0.0, 1.0, 0.144239225529126, float, 0.2),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P100', 0.0, 1.0, 0.0432411565305524, float, 0.2),
    ('MAIN_CONSTR_LOCAL_MAX_ENTROPY_P00', 0.0, 1.0, 0.861818212227932, float, 0.2),
    ('MAIN_CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.0, 1.0, 0.791560699481555, float, 0.2),
    ('MAIN_CONSTR_LOCAL_MAX_ENTROPY_P25', 0.0, 1.0, 0.989068024598509, float, 0.2),
    ('MAIN_CONSTR_LOCAL_MAX_ENTROPY_P50', 0.0, 1.0, 0.943635158077881, float, 0.2),
    ('MAIN_CONSTR_LOCAL_MAX_ENTROPY_P100', 0.0, 1.0, 0.771890712726711, float, 0.2),
]

PARAMETER_MAPPING = {
    'SEL_PERIOD_SCALE_LE7': ('src/c/parameters/params_cache_period.c', 'g_sel_period_scale_le7', 'double'),
    'SEL_PERIOD_SCALE_S8': ('src/c/parameters/params_cache_period.c', 'g_sel_period_scale_s8', 'double'),
    'SEL_PERIOD_SCALE_S9': ('src/c/parameters/params_cache_period.c', 'g_sel_period_scale_s9', 'double'),
    'SEL_CACHE_COMPACT_PERIOD_LE7': ('src/c/parameters/params_cache_period.c', 'g_sel_compact_period_le7', 'double'),
    'SEL_CACHE_COMPACT_PERIOD_S8': ('src/c/parameters/params_cache_period.c', 'g_sel_compact_period_s8', 'double'),
    'SEL_CACHE_COMPACT_PERIOD_S9': ('src/c/parameters/params_cache_period.c', 'g_sel_compact_period_s9', 'double'),
    'SEL_CACHE_RESCORE_PERIOD_LE7': ('src/c/parameters/params_cache_period.c', 'g_sel_rescore_period_le7', 'double'),
    'SEL_CACHE_RESCORE_PERIOD_S8': ('src/c/parameters/params_cache_period.c', 'g_sel_rescore_period_s8', 'double'),
    'SEL_CACHE_RESCORE_PERIOD_S9': ('src/c/parameters/params_cache_period.c', 'g_sel_rescore_period_s9', 'double'),
    'SEL_CACHE_BLEND_PERIOD_LE7': ('src/c/parameters/params_cache_period.c', 'g_sel_blend_period_le7', 'double'),
    'SEL_CACHE_BLEND_PERIOD_S8': ('src/c/parameters/params_cache_period.c', 'g_sel_blend_period_s8', 'double'),
    'SEL_CACHE_BLEND_PERIOD_S9': ('src/c/parameters/params_cache_period.c', 'g_sel_blend_period_s9', 'double'),
    'SEL_CACHE_SORT_PERIOD_LE7': ('src/c/parameters/params_cache_period.c', 'g_sel_sort_period_le7', 'double'),
    'SEL_CACHE_SORT_PERIOD_S8': ('src/c/parameters/params_cache_period.c', 'g_sel_sort_period_s8', 'double'),
    'SEL_CACHE_SORT_PERIOD_S9': ('src/c/parameters/params_cache_period.c', 'g_sel_sort_period_s9', 'double'),
    'NUM_SET_WARP_0_LE7': ('src/c/parameters/params_math.c', 'g_num_set_warp_0_le7', 'double'),
    'NUM_SET_WARP_1_LE7': ('src/c/parameters/params_math.c', 'g_num_set_warp_1_le7', 'double'),
    'NUM_SET_WARP_2_LE7': ('src/c/parameters/params_math.c', 'g_num_set_warp_2_le7', 'double'),
    'NUM_SET_WARP_0_S8': ('src/c/parameters/params_math.c', 'g_num_set_warp_0_s8', 'double'),
    'NUM_SET_WARP_1_S8': ('src/c/parameters/params_math.c', 'g_num_set_warp_1_s8', 'double'),
    'NUM_SET_WARP_2_S8': ('src/c/parameters/params_math.c', 'g_num_set_warp_2_s8', 'double'),
    'NUM_SET_WARP_0_S9': ('src/c/parameters/params_math.c', 'g_num_set_warp_0_s9', 'double'),
    'NUM_SET_WARP_1_S9': ('src/c/parameters/params_math.c', 'g_num_set_warp_1_s9', 'double'),
    'NUM_SET_WARP_2_S9': ('src/c/parameters/params_math.c', 'g_num_set_warp_2_s9', 'double'),
    'EFFECTIVE_DEPTH_C0': ('src/c/parameters/params_math.c', 'g_effective_depth_c0', 'double'),
    'EFFECTIVE_DEPTH_CD': ('src/c/parameters/params_math.c', 'g_effective_depth_cd', 'double'),
    'EFFECTIVE_DEPTH_CS': ('src/c/parameters/params_math.c', 'g_effective_depth_cs', 'double'),
    'EFFECTIVE_DEPTH_CDD': ('src/c/parameters/params_math.c', 'g_effective_depth_cdd', 'double'),
    'EFFECTIVE_DEPTH_CDS': ('src/c/parameters/params_math.c', 'g_effective_depth_cds', 'double'),
    'EFFECTIVE_DEPTH_CSS': ('src/c/parameters/params_math.c', 'g_effective_depth_css', 'double'),
    'WEIGHT_CELL_CONSTR_RATIO_LE7': ('src/c/parameters/params_math.c', 'g_weight_cell_constr_ratio_le7', 'double'),
    'WEIGHT_CELL_CONSTR_RATIO_S8': ('src/c/parameters/params_math.c', 'g_weight_cell_constr_ratio_s8', 'double'),
    'WEIGHT_CELL_CONSTR_RATIO_S9': ('src/c/parameters/params_math.c', 'g_weight_cell_constr_ratio_s9', 'double'),
    'WEIGHT_TOTAL_SCALE_LE7': ('src/c/parameters/params_math.c', 'g_weight_total_scale_le7', 'double'),
    'WEIGHT_TOTAL_SCALE_S8': ('src/c/parameters/params_math.c', 'g_weight_total_scale_s8', 'double'),
    'WEIGHT_TOTAL_SCALE_S9': ('src/c/parameters/params_math.c', 'g_weight_total_scale_s9', 'double'),
    'SEL_WEIGHT_CELL_CONSTR_RATIO_LE7': ('src/c/parameters/params_math.c', 'g_sel_weight_cell_constr_ratio_le7', 'double'),
    'SEL_WEIGHT_CELL_CONSTR_RATIO_S8': ('src/c/parameters/params_math.c', 'g_sel_weight_cell_constr_ratio_s8', 'double'),
    'SEL_WEIGHT_CELL_CONSTR_RATIO_S9': ('src/c/parameters/params_math.c', 'g_sel_weight_cell_constr_ratio_s9', 'double'),
    'SEL_POWER_CELL_LE7': ('src/c/parameters/params_math.c', 'g_sel_power_cell_le7', 'double'),
    'SEL_POWER_CELL_S8': ('src/c/parameters/params_math.c', 'g_sel_power_cell_s8', 'double'),
    'SEL_POWER_CELL_S9': ('src/c/parameters/params_math.c', 'g_sel_power_cell_s9', 'double'),
    'SEL_POWER_CONSTR_LE7': ('src/c/parameters/params_math.c', 'g_sel_power_constr_le7', 'double'),
    'SEL_POWER_CONSTR_S8': ('src/c/parameters/params_math.c', 'g_sel_power_constr_s8', 'double'),
    'SEL_POWER_CONSTR_S9': ('src/c/parameters/params_math.c', 'g_sel_power_constr_s9', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT0_LE7': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split0_le7', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S8': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split0_s8', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S9': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split0_s9', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_LE7': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split1_le7', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S8': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split1_s8', 'double'),
    'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S9': ('src/c/parameters/params_math.c', 'g_lookahead_score_weight_split1_s9', 'double'),
    'LOOKAHEAD_ENTROPY_WEIGHT_LE7': ('src/c/parameters/params_math.c', 'g_lookahead_entropy_weight_le7', 'double'),
    'LOOKAHEAD_ENTROPY_WEIGHT_S8': ('src/c/parameters/params_math.c', 'g_lookahead_entropy_weight_s8', 'double'),
    'LOOKAHEAD_ENTROPY_WEIGHT_S9': ('src/c/parameters/params_math.c', 'g_lookahead_entropy_weight_s9', 'double'),
    'DEPTH_WARP_0_LE7': ('src/c/parameters/params_math.c', 'g_depth_warp_0_le7', 'double'),
    'DEPTH_WARP_0_S8': ('src/c/parameters/params_math.c', 'g_depth_warp_0_s8', 'double'),
    'DEPTH_WARP_0_S9': ('src/c/parameters/params_math.c', 'g_depth_warp_0_s9', 'double'),
    'DEPTH_WARP_1_LE7': ('src/c/parameters/params_math.c', 'g_depth_warp_1_le7', 'double'),
    'DEPTH_WARP_1_S8': ('src/c/parameters/params_math.c', 'g_depth_warp_1_s8', 'double'),
    'DEPTH_WARP_1_S9': ('src/c/parameters/params_math.c', 'g_depth_warp_1_s9', 'double'),
    'DEPTH_WARP_2_LE7': ('src/c/parameters/params_math.c', 'g_depth_warp_2_le7', 'double'),
    'DEPTH_WARP_2_S8': ('src/c/parameters/params_math.c', 'g_depth_warp_2_s8', 'double'),
    'DEPTH_WARP_2_S9': ('src/c/parameters/params_math.c', 'g_depth_warp_2_s9', 'double'),
    'SEL_PERIOD_COEF_SQRT': ('src/c/parameters/params_double.c', 'g_sel_period_coef_sqrt', 'double'),
    'SEL_PERIOD_COEF_INV': ('src/c/parameters/params_double.c', 'g_sel_period_coef_inv', 'double'),
    'SCHED_LOCAL_WEIGHT': ('src/c/parameters/params_double.c', 'g_sched_local_weight', 'double'),
    'PERIOD_MATRIX_CONSTR_CONSTR': ('src/c/parameters/params_double.c', 'g_period_matrix_constr_constr', 'double'),
    'PERIOD_MATRIX_CONSTR_D1': ('src/c/parameters/params_double.c', 'g_period_matrix_constr_d1', 'double'),
    'PERIOD_MATRIX_CONSTR_D3': ('src/c/parameters/params_double.c', 'g_period_matrix_constr_d3', 'double'),
    'PERIOD_MATRIX_D1_CONSTR': ('src/c/parameters/params_double.c', 'g_period_matrix_d1_constr', 'double'),
    'PERIOD_MATRIX_D1_D1': ('src/c/parameters/params_double.c', 'g_period_matrix_d1_d1', 'double'),
    'PERIOD_MATRIX_D1_D3': ('src/c/parameters/params_double.c', 'g_period_matrix_d1_d3', 'double'),
    'PERIOD_MATRIX_D3_CONSTR': ('src/c/parameters/params_double.c', 'g_period_matrix_d3_constr', 'double'),
    'PERIOD_MATRIX_D3_D1': ('src/c/parameters/params_double.c', 'g_period_matrix_d3_d1', 'double'),
    'PERIOD_MATRIX_D3_D3': ('src/c/parameters/params_double.c', 'g_period_matrix_d3_d3', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_CONT_P00': ('src/c/parameters/params_int.c', 'g_lookahead_continue_min_entropy_p00', 'int'),
    'LOOKAHEAD_CONTINUE_SLOPE_P00': ('src/c/parameters/params_double.c', 'g_lookahead_continue_slope_p00', 'double'),
    'PERIOD_COEF_SCALE_P00': ('src/c/parameters/params_double.c', 'g_period_coef_scale_p00', 'double'),
    'PERIOD_COEF_UNSET_P00': ('src/c/parameters/params_double.c', 'g_period_coef_unset_p00', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P00': ('src/c/parameters/params_double.c', 'g_constr_local_min_entropy_p00', 'double'),
    'CONSTR_LOCAL_MAX_ENTROPY_P00': ('src/c/parameters/params_double.c', 'g_constr_local_max_entropy_p00', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_LINE_P00': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_min_entropy_p00', 'double'),
    'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P00': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_max_entropy_p00', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_CONT_P1_64': ('src/c/parameters/params_int.c', 'g_lookahead_continue_min_entropy_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_CONT_P25': ('src/c/parameters/params_int.c', 'g_lookahead_continue_min_entropy_p25', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_CONT_P50': ('src/c/parameters/params_int.c', 'g_lookahead_continue_min_entropy_p50', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_CONT_P100': ('src/c/parameters/params_int.c', 'g_lookahead_continue_min_entropy_p100', 'int'),
    'LOOKAHEAD_CONTINUE_SLOPE_P1_64': ('src/c/parameters/params_double.c', 'g_lookahead_continue_slope_p1_64', 'double'),
    'LOOKAHEAD_CONTINUE_SLOPE_P25': ('src/c/parameters/params_double.c', 'g_lookahead_continue_slope_p25', 'double'),
    'LOOKAHEAD_CONTINUE_SLOPE_P50': ('src/c/parameters/params_double.c', 'g_lookahead_continue_slope_p50', 'double'),
    'LOOKAHEAD_CONTINUE_SLOPE_P100': ('src/c/parameters/params_double.c', 'g_lookahead_continue_slope_p100', 'double'),
    'PERIOD_COEF_SCALE_P1_64': ('src/c/parameters/params_double.c', 'g_period_coef_scale_p1_64', 'double'),
    'PERIOD_COEF_SCALE_P25': ('src/c/parameters/params_double.c', 'g_period_coef_scale_p25', 'double'),
    'PERIOD_COEF_SCALE_P50': ('src/c/parameters/params_double.c', 'g_period_coef_scale_p50', 'double'),
    'PERIOD_COEF_SCALE_P100': ('src/c/parameters/params_double.c', 'g_period_coef_scale_p100', 'double'),
    'PERIOD_COEF_UNSET_P1_64': ('src/c/parameters/params_double.c', 'g_period_coef_unset_p1_64', 'double'),
    'PERIOD_COEF_UNSET_P25': ('src/c/parameters/params_double.c', 'g_period_coef_unset_p25', 'double'),
    'PERIOD_COEF_UNSET_P50': ('src/c/parameters/params_double.c', 'g_period_coef_unset_p50', 'double'),
    'PERIOD_COEF_UNSET_P100': ('src/c/parameters/params_double.c', 'g_period_coef_unset_p100', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P1_64': ('src/c/parameters/params_double.c', 'g_constr_local_min_entropy_p1_64', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P25': ('src/c/parameters/params_double.c', 'g_constr_local_min_entropy_p25', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P50': ('src/c/parameters/params_double.c', 'g_constr_local_min_entropy_p50', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P100': ('src/c/parameters/params_double.c', 'g_constr_local_min_entropy_p100', 'double'),
    'CONSTR_LOCAL_MAX_ENTROPY_P1_64': ('src/c/parameters/params_double.c', 'g_constr_local_max_entropy_p1_64', 'double'),
    'CONSTR_LOCAL_MAX_ENTROPY_P25': ('src/c/parameters/params_double.c', 'g_constr_local_max_entropy_p25', 'double'),
    'CONSTR_LOCAL_MAX_ENTROPY_P50': ('src/c/parameters/params_double.c', 'g_constr_local_max_entropy_p50', 'double'),
    'CONSTR_LOCAL_MAX_ENTROPY_P100': ('src/c/parameters/params_double.c', 'g_constr_local_max_entropy_p100', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_LINE_P1_64': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_min_entropy_p1_64', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_LINE_P25': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_min_entropy_p25', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_LINE_P50': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_min_entropy_p50', 'double'),
    'PRUNE_MIN_ENTROPY_LA_PROP_LINE_P100': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_min_entropy_p100', 'double'),
    'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P1_64': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_max_entropy_p1_64', 'double'),
    'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P25': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_max_entropy_p25', 'double'),
    'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P50': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_max_entropy_p50', 'double'),
    'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P100': ('src/c/parameters/params_double.c', 'g_lookahead_constr_local_max_entropy_p100', 'double'),
    'PRUNE_MIN_ENTROPY_CONSTR_P00': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_constr_p00', 'int'),
    'PRUNE_MIN_ENTROPY_CONSTR_P1_64': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_constr_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_CONSTR_P25': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_constr_p25', 'int'),
    'PRUNE_MIN_ENTROPY_CONSTR_P50': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_constr_p50', 'int'),
    'PRUNE_MIN_ENTROPY_CONSTR_P100': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_constr_p100', 'int'),
    'PRUNE_MIN_ENTROPY_D1_P00': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d1_p00', 'int'),
    'PRUNE_MIN_ENTROPY_D1_P1_64': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d1_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_D1_P25': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d1_p25', 'int'),
    'PRUNE_MIN_ENTROPY_D1_P50': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d1_p50', 'int'),
    'PRUNE_MIN_ENTROPY_D1_P100': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d1_p100', 'int'),
    'PRUNE_MIN_ENTROPY_D3_P00': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d3_p00', 'int'),
    'PRUNE_MIN_ENTROPY_D3_P1_64': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d3_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_D3_P25': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d3_p25', 'int'),
    'PRUNE_MIN_ENTROPY_D3_P50': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d3_p50', 'int'),
    'PRUNE_MIN_ENTROPY_D3_P100': ('src/c/parameters/params_int.c', 'g_prune_min_entropy_d3_p100', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_GRID_P00': ('src/c/parameters/params_int.c', 'g_lookahead_constr_global_min_entropy_p00', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_GRID_P1_64': ('src/c/parameters/params_int.c', 'g_lookahead_constr_global_min_entropy_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_GRID_P25': ('src/c/parameters/params_int.c', 'g_lookahead_constr_global_min_entropy_p25', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_GRID_P50': ('src/c/parameters/params_int.c', 'g_lookahead_constr_global_min_entropy_p50', 'int'),
    'PRUNE_MIN_ENTROPY_LA_PROP_GRID_P100': ('src/c/parameters/params_int.c', 'g_lookahead_constr_global_min_entropy_p100', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P00': ('src/c/parameters/params_int.c', 'g_main_continue_min_entropy_p00', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P1_64': ('src/c/parameters/params_int.c', 'g_main_continue_min_entropy_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P25': ('src/c/parameters/params_int.c', 'g_main_continue_min_entropy_p25', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P50': ('src/c/parameters/params_int.c', 'g_main_continue_min_entropy_p50', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_P100': ('src/c/parameters/params_int.c', 'g_main_continue_min_entropy_p100', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P00': ('src/c/parameters/params_int.c', 'g_main_constr_global_min_entropy_p00', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P1_64': ('src/c/parameters/params_int.c', 'g_main_constr_global_min_entropy_p1_64', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P25': ('src/c/parameters/params_int.c', 'g_main_constr_global_min_entropy_p25', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P50': ('src/c/parameters/params_int.c', 'g_main_constr_global_min_entropy_p50', 'int'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_P100': ('src/c/parameters/params_int.c', 'g_main_constr_global_min_entropy_p100', 'int'),
    'MAIN_CONTINUE_SLOPE_P00': ('src/c/parameters/params_double.c', 'g_main_continue_slope_p00', 'double'),
    'MAIN_CONTINUE_SLOPE_P1_64': ('src/c/parameters/params_double.c', 'g_main_continue_slope_p1_64', 'double'),
    'MAIN_CONTINUE_SLOPE_P25': ('src/c/parameters/params_double.c', 'g_main_continue_slope_p25', 'double'),
    'MAIN_CONTINUE_SLOPE_P50': ('src/c/parameters/params_double.c', 'g_main_continue_slope_p50', 'double'),
    'MAIN_CONTINUE_SLOPE_P100': ('src/c/parameters/params_double.c', 'g_main_continue_slope_p100', 'double'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P00': ('src/c/parameters/params_double.c', 'g_main_constr_local_min_entropy_p00', 'double'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P1_64': ('src/c/parameters/params_double.c', 'g_main_constr_local_min_entropy_p1_64', 'double'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P25': ('src/c/parameters/params_double.c', 'g_main_constr_local_min_entropy_p25', 'double'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P50': ('src/c/parameters/params_double.c', 'g_main_constr_local_min_entropy_p50', 'double'),
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P100': ('src/c/parameters/params_double.c', 'g_main_constr_local_min_entropy_p100', 'double'),
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P00': ('src/c/parameters/params_double.c', 'g_main_constr_local_max_entropy_p00', 'double'),
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P1_64': ('src/c/parameters/params_double.c', 'g_main_constr_local_max_entropy_p1_64', 'double'),
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P25': ('src/c/parameters/params_double.c', 'g_main_constr_local_max_entropy_p25', 'double'),
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P50': ('src/c/parameters/params_double.c', 'g_main_constr_local_max_entropy_p50', 'double'),
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P100': ('src/c/parameters/params_double.c', 'g_main_constr_local_max_entropy_p100', 'double'),
}

# PARAM_CONSTRAINTS defines linear constraints between parameters.
# Format: (param_min_name, param_max_name, eps)
# enforces: physical_value(param_min_name) <= physical_value(param_max_name) + eps
PARAM_CONSTRAINTS = [
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_LE7', 'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_LE7', 0.0),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S8', 'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S8', 0.0),
    ('LOOKAHEAD_SCORE_WEIGHT_SPLIT0_S9', 'LOOKAHEAD_SCORE_WEIGHT_SPLIT1_S9', 0.0),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P00', 'CONSTR_LOCAL_MAX_ENTROPY_P00', 0.05),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P00', 'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P00', 0.05),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P1_64', 'CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.05),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P1_64', 'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.05),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P25', 'CONSTR_LOCAL_MAX_ENTROPY_P25', 0.05),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P25', 'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P25', 0.05),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P50', 'CONSTR_LOCAL_MAX_ENTROPY_P50', 0.05),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P50', 'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P50', 0.05),
    ('PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P100', 'CONSTR_LOCAL_MAX_ENTROPY_P100', 0.05),
    ('PRUNE_MIN_ENTROPY_LA_PROP_LINE_P100', 'LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_P100', 0.05),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P00', 'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P00', 0.05),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P1_64', 'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P1_64', 0.05),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P25', 'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P25', 0.05),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P50', 'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P50', 0.05),
    ('PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_P100', 'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P100', 0.05),
]

# PARAM_SCALES declares the tuning scale of a parameter; unlisted parameters
# are linear. Optimizers work in tuning coordinates u in [0, 1]:
#   linear: u = (value - min) / (max - min)
#   log:    u = log(value / min) / log(max / min)
# so a fixed step in u is an additive change for a linear parameter and a
# multiplicative one for a log parameter. Bounds stay physical.
#
# PERIOD_COEF_SCALE_* (issue #110): the tuned values (74..1267) sit at the
# bottom of [2.5, 12500], where a linear step sized for the range overshoots
# the small values. In log coordinates the range is log(5000) ~= 8.52, and
# perturb_scale 0.5 makes one sweep width (--perturb 0.03) 0.03 * 0.5 * 8.52
# ~= 0.128 in log units, a factor of about 1.14 per width: the +-0.5..+-4
# sweep grid spans factors 1.07..1.67, and SPSA's +-c probes are +-14 %.
LINEAR, LOG = 'linear', 'log'
PARAM_SCALES = {name: LOG for name, *_ in PARAM_METADATA
                if name.startswith('PERIOD_COEF_SCALE_')}

# FROZEN_PARAMS sit at a natural bound (issue #110): within about one sweep
# step of 0, or of 1.0 where the entropy gate is effectively off, so
# perturbations were clipped and wasted. They keep their current defaults and
# are excluded from every tune mode and sweep; requesting one is an error.
FROZEN_PARAMS = frozenset({
    'SEL_WEIGHT_CELL_CONSTR_RATIO_LE7',
    'SEL_WEIGHT_CELL_CONSTR_RATIO_S8',
    'SEL_WEIGHT_CELL_CONSTR_RATIO_S9',
    'CONSTR_LOCAL_MAX_ENTROPY_P25',
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY_P25',
    'MAIN_CONTINUE_SLOPE_P1_64',
    'SEL_CACHE_SORT_PERIOD_S8',
})

_ROWS = {row[0]: row for row in PARAM_METADATA}


def _validate_scales():
    for name, scale in PARAM_SCALES.items():
        _, low, high, _, kind, _ = _ROWS[name]
        if scale not in (LINEAR, LOG):
            raise ValueError(f'{name}: unknown scale {scale!r}')
        if scale == LOG and not (kind is float and 0 < low < high):
            raise ValueError(f'{name}: a log scale needs a float with 0 < min < max')
    unknown = FROZEN_PARAMS - _ROWS.keys()
    if unknown:
        raise ValueError(f'Unknown frozen parameters: {sorted(unknown)}')


_validate_scales()


def _row(param):
    """A PARAM_METADATA row, given either the row itself or its name."""
    return _ROWS[param] if isinstance(param, str) else param


def param_scale(param):
    """'linear' or 'log' for a parameter name or PARAM_METADATA row."""
    return PARAM_SCALES.get(param if isinstance(param, str) else param[0], LINEAR)


def to_unit(param, value, scale=None):
    """Physical value -> tuning coordinate in [0, 1] (clipped to the bounds).

    param is a name or a PARAM_METADATA row; scale overrides PARAM_SCALES
    (e.g. the scale recorded in an older run's sidecar).
    """
    _, low, high, _, _, _ = _row(param)
    if not high > low:
        return 0.0
    value = min(high, max(low, value))
    if (scale or param_scale(param)) == LOG:
        return math.log(value / low) / math.log(high / low)
    return (value - low) / (high - low)


def from_unit(param, u, scale=None, rounded=True):
    """Tuning coordinate -> physical value; u is clipped to [0, 1].

    Integer parameters are rounded unless rounded=False.
    """
    _, low, high, _, kind, _ = _row(param)
    u = min(1.0, max(0.0, u))
    if not high > low or u == 0.0:
        value = low
    elif u == 1.0:
        value = high
    elif (scale or param_scale(param)) == LOG:
        value = min(high, max(low, low * math.exp(u * math.log(high / low))))
    else:
        value = low + u * (high - low)
    return int(round(value)) if kind is int and rounded else value


def offset_value(param, value, offset, scale=None, rounded=True):
    """Move a physical value by offset tuning coordinates, within the bounds."""
    return from_unit(param, to_unit(param, value, scale) + offset, scale, rounded)


def require_tunable(names):
    """Raise ValueError if any of names is frozen."""
    frozen = sorted(set(names) & FROZEN_PARAMS)
    if frozen:
        raise ValueError('Frozen parameters cannot be tuned: ' + ', '.join(frozen)
                         + ' (see FROZEN_PARAMS in param_metadata.py)')


STRATEGY_PARAM_NAMES = set()
EFFECTIVE_DEPTH_PARAM_NAMES = set()
# D3 lookahead is off by default (src/c/parameters/lookahead_depth.c). Its thresholds and
# period-matrix entries stay out of the strategy groups; sweep them on their
# own once D3 is enabled.
D3_PARAM_NAMES = set()
# Subsection membership is classified here, alongside the existing
# effective-depth and math groups, from the parameter metadata below.
STRATEGY_PARAM_GROUPS = {
    "effective-depth": EFFECTIVE_DEPTH_PARAM_NAMES,
    "prune-method": set(),
    "prune-line": set(),
    "check-lookahead": set(),
    "check-main": set(),
    "lookahead-continue": set(),
    "main-continue": set(),
    "period-base": set(),
    "period-matrix": set(),
}
MATH_PARAM_GROUPS = {
    "all": set(),
    "7": set(),
    "8": set(),
    "9": set()
}

for name, *etc in PARAM_METADATA:
    filepath, _, _ = PARAMETER_MAPPING.get(name, ("", "", ""))
    if re.search(r"(^|_)D3(_|$)", name):
        D3_PARAM_NAMES.add(name)
    elif name.startswith("EFFECTIVE_DEPTH_"):
        EFFECTIVE_DEPTH_PARAM_NAMES.add(name)
        STRATEGY_PARAM_NAMES.add(name)
    elif filepath in ("src/c/parameters/params_math.c", "src/c/parameters/params_cache_period.c"):
        if name.endswith("_LE7"):
            MATH_PARAM_GROUPS["7"].add(name)
        elif name.endswith("_S8"):
            MATH_PARAM_GROUPS["8"].add(name)
        elif name.endswith("_S9"):
            MATH_PARAM_GROUPS["9"].add(name)
        else:
            MATH_PARAM_GROUPS["all"].add(name)
    else:
        STRATEGY_PARAM_NAMES.add(name)
        if re.fullmatch(r"PRUNE_MIN_ENTROPY_(CONSTR|D1)_P(00|1_64|25|50|100)",
                        name):
            STRATEGY_PARAM_GROUPS["prune-method"].add(name)
        elif name.startswith(("PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_",
                              "CONSTR_LOCAL_MAX_ENTROPY_")):
            STRATEGY_PARAM_GROUPS["prune-line"].add(name)
        elif name.startswith(("PRUNE_MIN_ENTROPY_LA_PROP_GRID_",
                              "PRUNE_MIN_ENTROPY_LA_PROP_LINE_",
                              "LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_")):
            STRATEGY_PARAM_GROUPS["check-lookahead"].add(name)
        elif name.startswith(("PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_",
                              "PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_",
                              "MAIN_CONSTR_LOCAL_MAX_ENTROPY_")):
            STRATEGY_PARAM_GROUPS["check-main"].add(name)
        elif name.startswith(("PRUNE_MIN_ENTROPY_LA_PROP_CONT_",
                              "LOOKAHEAD_CONTINUE_SLOPE_")):
            STRATEGY_PARAM_GROUPS["lookahead-continue"].add(name)
        elif name.startswith(("PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_",
                              "MAIN_CONTINUE_SLOPE_")):
            STRATEGY_PARAM_GROUPS["main-continue"].add(name)
        elif name.startswith(("SEL_PERIOD_COEF_", "PERIOD_COEF_SCALE_",
                              "PERIOD_COEF_UNSET_")):
            STRATEGY_PARAM_GROUPS["period-base"].add(name)
        elif name.startswith(("SCHED_LOCAL_WEIGHT", "PERIOD_MATRIX_")):
            STRATEGY_PARAM_GROUPS["period-matrix"].add(name)

def get_active_param_names(tune_mode, size, include_frozen=False):
    """Parameters a tune mode tunes for a size, without FROZEN_PARAMS.

    include_frozen=True gives the membership before freezing, e.g. to read
    historical runs that still tuned them.
    """
    active_math = set(MATH_PARAM_GROUPS["all"])
    if str(size) in MATH_PARAM_GROUPS:
        active_math.update(MATH_PARAM_GROUPS[str(size)])

    if tune_mode == "effective-depth":
        names = set(EFFECTIVE_DEPTH_PARAM_NAMES)
    elif tune_mode == "math":
        names = active_math
    elif tune_mode == "strategy":
        names = set(STRATEGY_PARAM_NAMES)
    else:
        names = STRATEGY_PARAM_NAMES.union(active_math)
    return names if include_frozen else names - FROZEN_PARAMS
