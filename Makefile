NAME = skyscraper_solver

CC = gcc
CFLAGS = -Wall -Wextra -Werror -O2 -flto
PYTHON ?= python

# Source membership of every build component (CLI, library, WASM, Python
# adapter) is defined once, in src/c/components.mk.
SRC_DIR = src/c
include $(SRC_DIR)/components.mk

OBJ_DIR = obj

SRCS = $(SKY_CLI_SRCS)
INCLUDES = $(addprefix -I,$(SKY_CLI_INCLUDE_DIRS))
LIBRARY_INCLUDES = $(addprefix -I,$(SKY_LIBRARY_INCLUDE_DIRS))

# Objects keep their path relative to src/c (obj/core/bit_ops.o, ...) inside
# the variant's own object directory.
OBJS = $(SRCS:$(SRC_DIR)/%.c=$(OBJ_DIR)/%.o)
DEPS = $(OBJS:.o=.d)

# Python tooling invoked by make (test, generate, check-generated, a
# WORK_MODEL header) is imported from src/python; building the CLI itself
# never runs Python.
ifeq ($(OS),Windows_NT)
	BINARY = $(NAME).exe
	CLEAN_CMD = if exist $(OBJ_DIR) rmdir /S /Q $(OBJ_DIR)
	FCLEAN_CMD = if exist $(BINARY) del /Q /F $(BINARY)
	MKDIR_CMD = if not exist $(subst /,\,$(@D)) mkdir $(subst /,\,$(@D))
	PATH_SEP = ;
else
	BINARY = $(NAME)
	CLEAN_CMD = rm -rf $(OBJ_DIR)
	FCLEAN_CMD = rm -f $(BINARY)
	MKDIR_CMD = mkdir -p $(@D)
	PATH_SEP = :
endif
TOOLS_PYTHONPATH = $(CURDIR)/src/python$(if $(PYTHONPATH),$(PATH_SEP)$(PYTHONPATH))

ifeq ($(INSTRUMENT),1)
	OBJ_DIR = obj_instrumented
	BINARY = $(NAME)_work
	ifeq ($(OS),Windows_NT)
		BINARY = $(NAME)_work.exe
	endif
	CFLAGS += -DWORK_INSTRUMENTED
endif

ifeq ($(MICRO_TIMING),1)
ifneq ($(INSTRUMENT),1)
$(error MICRO_TIMING requires INSTRUMENT=1)
endif
	OBJ_DIR = obj_micro_timing
	BINARY = $(NAME)_work_micro
	ifeq ($(OS),Windows_NT)
		BINARY = $(NAME)_work_micro.exe
	endif
	CFLAGS += -DWORK_MICRO_TIMING
endif

ifeq ($(WORK_TIMEOUT),1)
ifneq ($(INSTRUMENT),1)
$(error WORK_TIMEOUT requires INSTRUMENT=1)
endif
ifeq ($(MICRO_TIMING),1)
$(error WORK_TIMEOUT and MICRO_TIMING are separate builds)
endif
	OBJ_DIR = obj_work_tuning
	BINARY = $(NAME)_work_tuning
	ifeq ($(OS),Windows_NT)
		BINARY = $(NAME)_work_tuning.exe
	endif
	CFLAGS += -DWORK_TIMEOUT -ffp-contract=off
	# The default model's header is committed (src/c/instrumentation), so this
	# build needs no Python. WORK_MODEL=path generates one for another model
	# into generated/, which precedes the source directories.
	ifdef WORK_MODEL
		WORK_HEADER = generated/work_calibration_coefficients.h
		CFLAGS += -Igenerated
	endif
endif

# Opt-in compiler profiles for performance comparison (docs/performance.md).
# `make PROFILE=o3` builds skyscraper_solver_o3 from obj_profiles/o3/obj; the
# variants above combine with a profile (INSTRUMENT=1 PROFILE=o3 builds
# skyscraper_solver_work_o3). Without PROFILE nothing changes. Profile-guided
# optimisation takes two builds: PROFILE=pgo-generate, a training run of that
# binary, then PROFILE=pgo-use, which reads each object's counts from the
# pgo-generate object directory.
SKY_PROFILES = baseline no-lto o3 ipa-clone inline fp-contract-off \
	mutable-params pgo-generate pgo-use x86-64-v2 x86-64-v3 x86-64-v3-fp-contract-off
PROFILE_CFLAGS_baseline =
PROFILE_CFLAGS_no-lto = -fno-lto
PROFILE_CFLAGS_o3 = -O3
PROFILE_CFLAGS_ipa-clone = -fipa-cp-clone
PROFILE_CFLAGS_inline = -finline-functions --param max-inline-insns-single=200 \
	--param max-inline-insns-auto=30
PROFILE_CFLAGS_fp-contract-off = -ffp-contract=off
PROFILE_CFLAGS_mutable-params = -DSKY_MUTABLE_PARAMETERS
PROFILE_CFLAGS_pgo-generate = -fprofile-generate -fprofile-update=single
PROFILE_CFLAGS_pgo-use = -fprofile-use -fprofile-partial-training \
	-Wno-missing-profile
# x86-64 only: the baseline ISA has no fused multiply-add, so contraction
# changes nothing there. These two show its effect where FMA exists.
PROFILE_CFLAGS_x86-64-v2 = -march=x86-64-v2
PROFILE_CFLAGS_x86-64-v3 = -march=x86-64-v3
PROFILE_CFLAGS_x86-64-v3-fp-contract-off = -march=x86-64-v3 -ffp-contract=off

ifdef PROFILE
ifeq ($(filter $(PROFILE),$(SKY_PROFILES)),)
$(error Unknown PROFILE=$(PROFILE); known profiles: $(SKY_PROFILES))
endif
	PROFILE_BASE_OBJ_DIR := $(OBJ_DIR)
	OBJ_DIR := obj_profiles/$(PROFILE)/$(OBJ_DIR)
	BINARY := $(patsubst %.exe,%,$(BINARY))_$(PROFILE)$(suffix $(BINARY))
	CFLAGS += $(PROFILE_CFLAGS_$(PROFILE))
ifeq ($(PROFILE),pgo-use)
	PGO_DATA_DIR = obj_profiles/pgo-generate/$(PROFILE_BASE_OBJ_DIR)
	OBJ_PROFILE_FLAGS = -fprofile-use=$(PGO_DATA_DIR)/$*.gcda
endif
endif

ifeq ($(DEBUG),1)
	CFLAGS += -fsanitize=address,undefined -g
endif

all: $(BINARY)

ifneq ($(WORK_HEADER),)
# Force the generator to check the selected model even when the path changes.
# It preserves the header timestamp if the contents are unchanged.
.PHONY: FORCE_WORK_HEADER
$(WORK_HEADER): export PYTHONPATH := $(TOOLS_PYTHONPATH)
$(WORK_HEADER): FORCE_WORK_HEADER
	$(PYTHON) -m skyscraper_tools.calibration.generate_work_calibration_header --model "$(WORK_MODEL)" --output "$@"

$(OBJ_DIR)/search_control/search_timeout_work.o: $(WORK_HEADER)
endif

$(BINARY): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $(BINARY)

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c
	@$(MKDIR_CMD)
	$(CC) $(CFLAGS) $(OBJ_PROFILE_FLAGS) $(INCLUDES) -MMD -MP -c $< -o $@

clean:
	$(CLEAN_CMD)

fclean: clean
	$(FCLEAN_CMD)

# Rebuild in a sub-make after cleaning, so that a parallel build cannot
# compile into the object directory while fclean removes it.
re: fclean
	$(MAKE) all

ifeq ($(NO_WARN),1)
    CFLAGS := $(filter-out -Werror,$(CFLAGS)) -w
endif


debug: fclean
	$(MAKE) DEBUG=1 all

instrumented:
	$(MAKE) INSTRUMENT=1 all

# VERIFY_ARGS optionally limits verification samples; the default runs all.
test: export PYTHONPATH := $(TOOLS_PYTHONPATH)
test: $(BINARY)
	$(PYTHON) -m skyscraper_tools.verification.verify_consistency -c $(BINARY) $(VERIFY_ARGS)

# Generated, committed sources: the parameter code from config/parameters.toml
# and the default work model's header. Normal builds never run these.
generate: export PYTHONPATH := $(TOOLS_PYTHONPATH)
generate:
	$(PYTHON) -m skyscraper_tools.parameters write
	$(PYTHON) -m skyscraper_tools.calibration.generate_work_calibration_header

check-generated: export PYTHONPATH := $(TOOLS_PYTHONPATH)
check-generated:
	$(PYTHON) -m skyscraper_tools.parameters check
	$(PYTHON) -m skyscraper_tools.calibration.generate_work_calibration_header --check

# Norminette over the CLI dependency closure (SKY_NORM_DIRS). Fails on
# style errors and also when the checker crashes or reports unreadable output.
norm:
	$(PYTHON) scripts/check_norminette.py $(SKY_NORM_DIRS)

# Browser solver with Emscripten (not part of the normal CLI build).
EMCC ?= emcc
WASM_OUTPUT ?= web/solver.js
WASM_FLAGS = -O3 -flto
wasm:
	$(EMCC) $(WASM_FLAGS) $(LIBRARY_INCLUDES) $(SKY_WASM_SRCS) \
		-s INVOKE_RUN=0 -s MODULARIZE=1 \
		-s EXPORT_NAME=createSkyscraperSolver \
		-s EXPORTED_FUNCTIONS='["_solve_web"]' \
		-s EXPORTED_RUNTIME_METHODS='["ccall"]' \
		-s ALLOW_MEMORY_GROWTH=1 -s INITIAL_MEMORY=67108864 \
		-o $(WASM_OUTPUT)

# Skip including dependency files if we are cleaning/rebuilding
ifeq ($(filter clean fclean re debug instrumented norm wasm generate check-generated,$(MAKECMDGOALS)),)
-include $(DEPS)
endif

.PHONY: all clean fclean re debug test instrumented norm wasm generate check-generated
