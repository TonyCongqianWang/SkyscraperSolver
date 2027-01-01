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
	src/c/core/byte_masks.c \
	src/c/core/candidates.c \
	src/c/core/cell_priors.c \
	src/c/core/clue_tables.c \
	src/c/core/line_check.c \
	src/c/core/line_scores.c \
	src/c/core/line_ways.c \
	src/c/core/node_selection.c \
	src/c/core/prior_tables.c \
	src/c/core/propagation.c \
	src/c/core/puzzle_init.c \
	src/c/core/puzzle_reset.c \
	src/c/core/puzzle_solver.c \
	src/c/core/puzzle_text.c \
	src/c/core/root_domain.c \
	src/c/core/root_layers.c \
	src/c/core/rule_checking.c \
	src/c/core/singles.c \
	src/c/core/size_tables.c \
	src/c/core/solution_growth.c \
	src/c/core/solution_storage.c \
	src/c/core/spot_tables.c \
	src/c/core/restarts.c \
	src/c/core/kept_path.c \
	src/c/core/lookahead.c \
	src/c/core/candidate_rows.c \
	src/c/core/tree_search.c

# Instance configuration: the algorithm parameters.
SKY_PARAMETERS_SRCS = \
	src/c/parameters/params_config.c \
	src/c/parameters/params_defaults.c

# Search stop requests and budgets.
SKY_SEARCH_CONTROL_SRCS = \
	src/c/search_control/search_stop.c \
	src/c/search_control/search_timeout.c

# Work counters and micro timing; each variant is selected by its own
# preprocessor guards, so every file is always compiled.
SKY_INSTRUMENTATION_SRCS = \
	src/c/instrumentation/monotonic_clock.c \
	src/c/instrumentation/work_instrumentation_disabled.c \
	src/c/instrumentation/work_instrumentation_enabled.c \
	src/c/instrumentation/work_instrumentation_micro_clock.c \
	src/c/instrumentation/work_instrumentation_micro_disabled.c \
	src/c/instrumentation/work_instrumentation_micro_enabled.c \
	src/c/instrumentation/work_instrumentation_names.c \
	src/c/instrumentation/work_model.c

# CLI front end: argument and stdin parsing, printing (results, work
# counters), the instance configuration hook and owned (malloc) solution
# storage. Only the CLI and the C test harnesses use it.
SKY_CLI_FRONTEND_SRCS = \
	src/c/cli/argument_parsing.c \
	src/c/cli/buffered_write.c \
	src/c/cli/cli_instance_config.c \
	src/c/cli/direct_write.c \
	src/c/cli/print_error.c \
	src/c/cli/print_grid.c \
	src/c/cli/print_io.c \
	src/c/cli/print_solver_summary.c \
	src/c/cli/print_work.c \
	src/c/cli/solution_storage_owned.c \
	src/c/cli/stdin_mode.c \
	src/c/cli/stdin_options.c \
	src/c/cli/stdin_read.c \
	src/c/cli/stdin_tokenize.c \
	src/c/cli/string_interface.c

# CLI process entry point.
SKY_CLI_ENTRY_SRCS = \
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
