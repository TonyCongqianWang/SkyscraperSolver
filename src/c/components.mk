# Shared C build component membership.
#
# Every consumer (Makefile CLI and variants, the WASM build, the native
# Python libraries and the C test harnesses) selects its sources from these
# lists instead of globbing the source tree. Paths are relative to the
# repository root. Keep this file plain: one `NAME = values` assignment per
# variable, `\` line continuations and `$(NAME)` references to variables
# defined above only. skyscraper_native.components parses it without make,
# and tests/python/test_build_components.py checks that every C source under
# src/c belongs to exactly one component.

# Directories searched for "header.h" includes. The library and its adapters
# see only the library's headers; the CLI (and the C test harnesses built on
# it) also see the CLI's own headers.
SKY_LIBRARY_INCLUDE_DIRS = \
	include \
	src/c/core \
	src/c/parameters \
	src/c/search_control \
	src/c/instrumentation

SKY_CLI_INCLUDE_DIRS = \
	$(SKY_LIBRARY_INCLUDE_DIRS) \
	src/c/cli

# Directories whose sources and headers form the CLI dependency closure,
# which must pass Norminette (make norm).
SKY_NORM_DIRS = \
	src/c/core \
	src/c/parameters \
	src/c/search_control \
	src/c/instrumentation \
	src/c/cli

# Solver core: search, propagation, selection and solution storage.
SKY_CORE_SRCS = \
	src/c/core/bit_ops.c \
	src/c/core/cell_bounds.c \
	src/c/core/cell_distance.c \
	src/c/core/check_node_validity.c \
	src/c/core/constraint_checking.c \
	src/c/core/constraint_selection.c \
	src/c/core/entropy.c \
	src/c/core/entropy_delta.c \
	src/c/core/entropy_weights.c \
	src/c/core/fixed_cells.c \
	src/c/core/grid_availability.c \
	src/c/core/grid_interface.c \
	src/c/core/grid_manipulation.c \
	src/c/core/grid_update.c \
	src/c/core/line_masks.c \
	src/c/core/line_potential.c \
	src/c/core/line_support.c \
	src/c/core/line_support_bwd.c \
	src/c/core/line_support_fwd.c \
	src/c/core/line_support_sides.c \
	src/c/core/lookahead_dive.c \
	src/c/core/lookahead_dive_internal.c \
	src/c/core/lookahead_marks.c \
	src/c/core/math_log.c \
	src/c/core/math_pow.c \
	src/c/core/math_sqrt.c \
	src/c/core/node_init.c \
	src/c/core/node_selection.c \
	src/c/core/node_selection_cache.c \
	src/c/core/node_selection_cache_api.c \
	src/c/core/node_selection_cache_api_lookahead.c \
	src/c/core/node_selection_cache_compact.c \
	src/c/core/node_selection_cache_copy.c \
	src/c/core/node_selection_cache_init.c \
	src/c/core/node_selection_cache_refresh.c \
	src/c/core/node_selection_cache_rescore.c \
	src/c/core/node_selection_drop.c \
	src/c/core/node_selection_drop_direct.c \
	src/c/core/node_selection_drop_tie.c \
	src/c/core/node_selection_drop_perm.c \
	src/c/core/node_selection_drop_init.c \
	src/c/core/node_selection_cache_sort.c \
	src/c/core/node_selection_cache_update.c \
	src/c/core/node_selection_eval.c \
	src/c/core/node_selection_score_strat.c \
	src/c/core/node_selection_transition.c \
	src/c/core/prune_check_constr.c \
	src/c/core/prune_check_constr_evaluate.c \
	src/c/core/prune_check_constr_propagate.c \
	src/c/core/prune_lookahead_loop.c \
	src/c/core/prune_method_lines.c \
	src/c/core/prune_strat_bucket.c \
	src/c/core/prune_strat_routing.c \
	src/c/core/pruning_configs.c \
	src/c/core/pruning_routines.c \
	src/c/core/pruning_schedule.c \
	src/c/core/value_lookahead.c \
	src/c/core/push_dirty_constraints.c \
	src/c/core/puzzle_init.c \
	src/c/core/puzzle_reset.c \
	src/c/core/puzzle_solver.c \
	src/c/core/puzzle_text.c \
	src/c/core/rule_checking.c \
	src/c/core/search_context.c \
	src/c/core/search_leaf.c \
	src/c/core/search_probe_context.c \
	src/c/core/search_result.c \
	src/c/core/search_transition.c \
	src/c/core/search_verification.c \
	src/c/core/sel_strat_routing.c \
	src/c/core/selection_lut.c \
	src/c/core/singles_queue.c \
	src/c/core/solution_info.c \
	src/c/core/solution_registration.c \
	src/c/core/solution_storage.c \
	src/c/core/transition_scoring.c \
	src/c/core/tree_search.c \
	src/c/core/tree_search_checks.c \
	src/c/core/tree_search_frame.c \
	src/c/core/tree_search_transition.c

# Instance configuration: algorithm parameters, their derived depth tables
# and the lookahead depth configuration.
SKY_PARAMETERS_SRCS = \
	src/c/parameters/lookahead_depth.c \
	src/c/parameters/params_cache_period_get.c \
	src/c/parameters/params_config.c \
	src/c/parameters/params_defaults.c \
	src/c/parameters/params_depth_arrays.c \
	src/c/parameters/params_depth_bounds.c \
	src/c/parameters/params_depth_cubic.c \
	src/c/parameters/params_depth_schedules.c \
	src/c/parameters/params_effective_depth.c \
	src/c/parameters/params_math_getters.c \
	src/c/parameters/params_size_poly.c \
	src/c/parameters/params_math_getters_lookahead.c \
	src/c/parameters/params_math_getters_sel.c \
	src/c/parameters/params_math_getters_drop.c \
	src/c/parameters/params_math_getters_tie.c

# Search stop requests, timeouts and budgets (all library backends).
SKY_SEARCH_CONTROL_SRCS = \
	src/c/search_control/search_stop.c \
	src/c/search_control/search_timeout.c \
	src/c/search_control/search_timeout_backend.c \
	src/c/search_control/search_timeout_backend_work.c \
	src/c/search_control/search_timeout_clock.c \
	src/c/search_control/search_timeout_model.c \
	src/c/search_control/search_timeout_status.c \
	src/c/search_control/search_timeout_thread_clock.c \
	src/c/search_control/search_timeout_work.c

# Work counters and micro timing; each variant is selected by its own
# preprocessor guards, so every file is always compiled.
SKY_INSTRUMENTATION_SRCS = \
	src/c/instrumentation/work_instrumentation_disabled.c \
	src/c/instrumentation/work_instrumentation_enabled.c \
	src/c/instrumentation/work_instrumentation_micro_clock.c \
	src/c/instrumentation/work_instrumentation_micro_disabled.c \
	src/c/instrumentation/work_instrumentation_micro_enabled.c \
	src/c/instrumentation/work_instrumentation_names.c

# CLI front end: argument and stdin parsing, printing (results, work
# counters, search status), the CLI's search budget, its instance
# configuration hook and owned (malloc) solution storage. Only the CLI and
# the C test harnesses use it.
SKY_CLI_FRONTEND_SRCS = \
	src/c/cli/argument_parsing.c \
	src/c/cli/cli_instance_config.c \
	src/c/cli/print_grid.c \
	src/c/cli/print_io.c \
	src/c/cli/print_solver_summary.c \
	src/c/cli/print_work.c \
	src/c/cli/search_timeout_cli.c \
	src/c/cli/solution_storage_owned.c \
	src/c/cli/stdin_mode.c \
	src/c/cli/stdin_tokenize.c \
	src/c/cli/string_interface.c

# CLI process entry point and its only environment reader.
SKY_CLI_ENTRY_SRCS = \
	src/c/cli/cli_env.c \
	src/c/cli/main.c

# Native C ABI (include/skyscraper/solver_api.h): caller-owned batch solving,
# budgets, stop requests and work counters. Used by the Python libraries and
# the WASM adapter.
SKY_NATIVE_API_SRCS = \
	src/c/interfaces/native/solver_api.c

# Python-only part of the ABI: the runtime parameter registry (sky_parameter_*),
# indexed by the generated params_table.h beside it.
SKY_PYTHON_ADAPTER_SRCS = \
	src/c/interfaces/python/parameters.c

# Browser (Emscripten) adapter: text input on top of the native C ABI.
SKY_WASM_ADAPTER_SRCS = \
	src/c/interfaces/wasm/wasm_api.c

# Consumers.
# Reusable solver library: everything except the CLI and the adapters.
SKY_LIBRARY_SRCS = \
	$(SKY_CORE_SRCS) \
	$(SKY_PARAMETERS_SRCS) \
	$(SKY_SEARCH_CONTROL_SRCS) \
	$(SKY_INSTRUMENTATION_SRCS)

# Native CLI (make) and the C test harnesses (which replace main.c).
SKY_CLI_SRCS = \
	$(SKY_LIBRARY_SRCS) \
	$(SKY_CLI_FRONTEND_SRCS) \
	$(SKY_CLI_ENTRY_SRCS)

# Native Python libraries (skyscraper_native.build).
SKY_PYTHON_SRCS = \
	$(SKY_LIBRARY_SRCS) \
	$(SKY_NATIVE_API_SRCS) \
	$(SKY_PYTHON_ADAPTER_SRCS)

# Browser solver (make wasm).
SKY_WASM_SRCS = \
	$(SKY_LIBRARY_SRCS) \
	$(SKY_NATIVE_API_SRCS) \
	$(SKY_WASM_ADAPTER_SRCS)
