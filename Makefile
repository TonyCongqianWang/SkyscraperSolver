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

# Python tooling invoked by make (test, generate, check-generated) is
# imported from src/python; building the CLI never runs Python.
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

# Opt-in compiler profiles (docs/performance.md). `make PROFILE=x86-64-v3`
# builds skyscraper_solver_x86-64-v3 from obj_profiles/x86-64-v3/obj; the
# variants above combine with a profile (INSTRUMENT=1 PROFILE=x86-64-v3 builds
# skyscraper_solver_work_x86-64-v3). Without PROFILE nothing changes. The
# profile's flags are passed separately (PROFILE_FLAGS), so a CFLAGS given on
# the command line cannot drop them from objects named after the profile.
# baseline: the default flags in a profile directory, the reference for
#   comparisons.
# x86-64-v3: code for x86-64 CPUs with AVX2, BMI1/2 and FMA (2013 onwards);
#   measured 2-15% faster. -ffp-contract=off keeps the default build's
#   floating-point rounding (no fused multiply-add). Not portable.
SKY_PROFILES = baseline x86-64-v3
PROFILE_CFLAGS_baseline =
PROFILE_CFLAGS_x86-64-v3 = -march=x86-64-v3 -ffp-contract=off

ifdef PROFILE
ifeq ($(filter $(PROFILE),$(SKY_PROFILES)),)
$(error Unknown PROFILE=$(PROFILE); known profiles: $(SKY_PROFILES))
endif
	OBJ_DIR := obj_profiles/$(PROFILE)/$(OBJ_DIR)
	BINARY := $(patsubst %.exe,%,$(BINARY))_$(PROFILE)$(suffix $(BINARY))
	PROFILE_FLAGS = $(PROFILE_CFLAGS_$(PROFILE))
endif

ifeq ($(DEBUG),1)
	CFLAGS += -fsanitize=address,undefined -g
endif

all: $(BINARY)

$(BINARY): $(OBJS)
	$(CC) $(CFLAGS) $(PROFILE_FLAGS) $(OBJS) -o $(BINARY)

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c
	@$(MKDIR_CMD)
	$(CC) $(CFLAGS) $(PROFILE_FLAGS) $(INCLUDES) -MMD -MP -c $< -o $@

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

# Generated, committed sources: the parameter code from
# config/parameters.toml. Normal builds never run these.
generate: export PYTHONPATH := $(TOOLS_PYTHONPATH)
generate:
	$(PYTHON) -m skyscraper_tools.parameters write

check-generated: export PYTHONPATH := $(TOOLS_PYTHONPATH)
check-generated:
	$(PYTHON) -m skyscraper_tools.parameters check

# Norminette over the CLI dependency closure (SKY_NORM_DIRS). Fails on
# style errors and also when the checker crashes or reports unreadable output.
norm:
	$(PYTHON) scripts/check_norminette.py $(SKY_NORM_DIRS)

# Browser solver with Emscripten (not part of the normal CLI build): one loader
# and two binaries, solver.wasm with SIMD and solver-nosimd.wasm for browsers
# without it (web/simd_fallback.js). Clang unrolls the scoring loops before it
# could vectorize them unless told not to. cmp: the binaries share the loader.
EMCC ?= emcc
WASM_OUTPUT ?= web/solver.js
WASM_FLAGS = -O3 -flto
WASM_SIMD_FLAGS = -msimd128 -fno-unroll-loops
WASM_NOSIMD_DIR = $(dir $(WASM_OUTPUT))nosimd
WASM_LINK = $(LIBRARY_INCLUDES) $(SKY_WASM_SRCS) \
		--pre-js web/simd_fallback.js \
		-s INVOKE_RUN=0 -s MODULARIZE=1 \
		-s EXPORT_NAME=createSkyscraperSolver \
		-s EXPORTED_FUNCTIONS='["_solve_web"]' \
		-s EXPORTED_RUNTIME_METHODS='["ccall"]' \
		-s ALLOW_MEMORY_GROWTH=1 -s INITIAL_MEMORY=67108864
wasm:
	$(EMCC) $(WASM_FLAGS) $(WASM_SIMD_FLAGS) $(WASM_LINK) -o $(WASM_OUTPUT)
	mkdir -p $(WASM_NOSIMD_DIR)
	$(EMCC) $(WASM_FLAGS) $(WASM_LINK) -o $(WASM_NOSIMD_DIR)/$(notdir $(WASM_OUTPUT))
	cmp $(WASM_OUTPUT) $(WASM_NOSIMD_DIR)/$(notdir $(WASM_OUTPUT))
	mv $(WASM_NOSIMD_DIR)/$(notdir $(WASM_OUTPUT:.js=.wasm)) $(WASM_OUTPUT:.js=-nosimd.wasm)
	rm $(WASM_NOSIMD_DIR)/$(notdir $(WASM_OUTPUT))
	rmdir $(WASM_NOSIMD_DIR)

# Skip including dependency files if we are cleaning/rebuilding
ifeq ($(filter clean fclean re debug instrumented norm wasm generate check-generated,$(MAKECMDGOALS)),)
-include $(DEPS)
endif

.PHONY: all clean fclean re debug test instrumented norm wasm generate check-generated
