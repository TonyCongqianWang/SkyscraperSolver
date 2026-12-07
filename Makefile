NAME = skyscraper_solver

CC = gcc
CFLAGS = -Wall -Wextra -Werror -O2 -flto

SRC_DIR = src
OBJ_DIR = obj

SRCS = $(wildcard $(SRC_DIR)/*.c)

OBJS = $(SRCS:$(SRC_DIR)/%.c=$(OBJ_DIR)/%.o)
DEPS = $(OBJS:.o=.d)

ifeq ($(OS),Windows_NT)
	BINARY = $(NAME).exe
	CLEAN_CMD = if exist $(OBJ_DIR) rmdir /S /Q $(OBJ_DIR)
	FCLEAN_CMD = if exist $(BINARY) del /Q /F $(BINARY)
	MKDIR_CMD = if not exist $(OBJ_DIR) mkdir $(OBJ_DIR)
else
	BINARY = $(NAME)
	CLEAN_CMD = rm -rf $(OBJ_DIR)
	FCLEAN_CMD = rm -f $(BINARY)
	MKDIR_CMD = mkdir -p $(OBJ_DIR)
endif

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
	WORK_MODEL ?= calibration/work_calibration.model.json
	WORK_HEADER = generated/work_calibration_coefficients.h
	CFLAGS += -DWORK_TIMEOUT -ffp-contract=off -Igenerated -I$(SRC_DIR)
endif

ifeq ($(DEBUG),1)
	CFLAGS += -fsanitize=address,undefined -g
endif

all: $(BINARY)

ifeq ($(WORK_TIMEOUT),1)
# Force the generator to check the selected model even when the path changes.
# It preserves the header timestamp if the contents are unchanged.
.PHONY: FORCE_WORK_HEADER
$(WORK_HEADER): FORCE_WORK_HEADER
	python python_scripts/generate_work_calibration_header.py --model "$(WORK_MODEL)" --output "$@"

$(OBJ_DIR)/search_timeout_work.o: $(WORK_HEADER)
endif

$(BINARY): $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) -o $(BINARY)

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c | $(OBJ_DIR)
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

$(OBJ_DIR):
	$(MKDIR_CMD)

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
test: $(BINARY)
	python python_scripts/verify_consistency.py -c $(BINARY) $(VERIFY_ARGS)

# Skip including dependency files if we are cleaning/rebuilding
ifeq ($(filter clean fclean re debug instrumented,$(MAKECMDGOALS)),)
-include $(DEPS)
endif

.PHONY: all clean fclean re debug test instrumented


