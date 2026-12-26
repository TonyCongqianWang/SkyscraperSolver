#ifndef SKYSCRAPER_SOLVER_API_H
#define SKYSCRAPER_SOLVER_API_H
#include <stddef.h>
#include <stdint.h>
#if defined(_WIN32)
# define SKY_API __declspec(dllexport)
#else
# define SKY_API __attribute__((visibility("default")))
#endif

/* Native C ABI of the solver library, implemented in
 * src/c/interfaces/native/solver_api.c (sky_parameter_* and
 * sky_set_parameters in src/c/interfaces/python/parameters.c, Python
 * libraries only). Consumers: the Python bindings (ctypes) and the WASM
 * adapter. No variables are exported.
 *
 * ABI v9. All buffers are caller-owned, aligned and nonoverlapping.
 * Lengths are bytes. A null optional buffer must have zero length.
 * Status precedence: ERROR > OUT_OF_MEMORY > CANCELLED > TIMEOUT > LIMIT > COMPLETE. */
enum sky_status {
    SKY_UNPROCESSED = 0, SKY_COMPLETE = 1, SKY_LIMIT = 2,
    SKY_CANCELLED = 3, SKY_INVALID = 4, SKY_ERROR = 5, SKY_TIMEOUT = 6,
    /* The storage for the solutions could not grow. Those found before are
     * counted and stored. */
    SKY_OUT_OF_MEMORY = 7
};
enum sky_capability { SKY_TUNABLE = 1, SKY_WORK = 2, SKY_MICRO = 4 };
/* The size of the search, deterministic and counted in every variant:
 * nodes: guesses made, and the root; clue_checks: clues that propagation
 * checked against their side of a line; cells_checked: the cells of these
 * sides. */
typedef struct {
    uint64_t solutions_found, nodes, clue_checks, cells_checked;
    uint64_t setup_ns, solve_ns, stored;
    uint32_t status, reserved;
} sky_result;
typedef struct { void *data; size_t bytes; } sky_buffer;
/* Per-row search budgets; zero disables each one. They are checked only at
 * the existing main-node checkpoint, and the first to expire stops the row
 * with SKY_TIMEOUT. Both are deterministic: work_seconds is predicted work
 * and needs sky_set_work_model. Every row is validated (finite and
 * non-negative) before any row starts. The solver has no budget in real
 * time: a caller that wants one calls sky_request_stop from another thread. */
typedef struct {
    uint64_t main_node_limit;
    double work_seconds;
} sky_budget;
/* Like realloc: returns the block with its new size, maybe elsewhere, or NULL if
 * there is no memory, and then leaves the old block as it is. */
typedef void *(*sky_resize)(void *block, size_t bytes);
typedef struct {
    size_t count;
    uint32_t size, timing;
    uint64_t max_solutions;
    sky_buffer workspace, scratch, clues, givens, results, grids, work, micro;
    sky_buffer budgets; /* optional: count sky_budget entries */
    /* Optional, only with max_solutions 0: size * size uint16_t per row, cell
     * by cell in row-major order. Bit v - 1 is set if a solution found has
     * value v there. If the row is COMPLETE, these are the smallest domains
     * that keep all solutions. All zero without a solution. */
    sky_buffer domains;
    /* Optional, only for a single row without grids. The scratch may then be
     * a block of any size from sky_scratch_size(1) that resize can enlarge
     * whenever it is full. After the call scratch is the block to free, with
     * its current size, also if the call failed. It starts with the stored solutions, size * size bytes
     * each. */
    sky_resize resize;
} sky_batch;

SKY_API uint32_t sky_abi_version(void);
SKY_API uint32_t sky_capabilities(void);
SKY_API uint32_t sky_max_size(void);
SKY_API size_t sky_workspace_size(void);
SKY_API size_t sky_workspace_alignment(void);
SKY_API size_t sky_scratch_size(uint64_t limit);
SKY_API size_t sky_scratch_alignment(void);
SKY_API size_t sky_result_size(void);
SKY_API size_t sky_batch_size(void);
SKY_API size_t sky_budget_size(void);
/* Static "variant=...;abi=...;commit=...;compiler=..." string. */
SKY_API const char *sky_build_info(void);
SKY_API size_t sky_work_count(void);
SKY_API const char *sky_work_name(size_t index);
SKY_API uint64_t sky_micro_ticks_per_second(void);
/* Initialize once before any solve, stop, parameter or work-model call on
 * this workspace. A workspace is one solver instance: it holds its own
 * parameters (initially the compiled defaults), work model (initially
 * none), work counters, stop flag and solve state.
 * Different workspaces may be used from different threads at once; one
 * workspace must not be used by two calls at once, except for the stop
 * calls below. */
SKY_API int sky_workspace_init(void *workspace, size_t bytes);
/* The pointer must refer to an initialized workspace. These are atomic
 * operations and may be called concurrently with sky_solve_batch. */
SKY_API void sky_request_stop(void *workspace);
SKY_API void sky_clear_stop(void *workspace);
/* Return 0 on success (including cancellation); -1 on invalid batch,
 * including any invalid budget or a work budget on a workspace without a
 * work model.
 * Results of rows not started are marked UNPROCESSED. Budgets apply to one
 * row each and are cleared before the next row and when the call returns.
 * *processed counts the finished rows and is updated as each one ends, so
 * another thread may read it to follow the progress. */
SKY_API int sky_solve_batch(sky_batch *batch, size_t *processed);

SKY_API size_t sky_parameter_count(void);
SKY_API const char *sky_parameter_name(size_t index);
SKY_API int sky_parameter_integer(size_t index);
/* The value in force for one initialized workspace. */
SKY_API double sky_parameter_value(const void *workspace, size_t index);
SKY_API double sky_parameter_default(size_t index);
/* Validate a complete vector (count, range, integrality): 0 or -1. */
SKY_API int sky_check_parameters(const double *values, size_t count);
/* Tunable variants only: apply a complete, valid vector to one workspace
 * atomically, or reset it to the compiled defaults. Return 0, or -1
 * without changing anything (always -1 on fixed-parameter variants). */
SKY_API int sky_set_parameters(void *workspace, const double *values,
    size_t count);
SKY_API int sky_reset_parameters(void *workspace);

/* Work variants only: the work model of one workspace, used by its
 * work_seconds budgets and kept across its solves (a new workspace has
 * none). Coefficients are seconds per count in sky_work_name order (count
 * must equal sky_work_count()), then the intercept in seconds. All must be
 * finite and non-negative. Returns 0, or -1 without changing the model. Clearing
 * returns -1 on variants without work counters. */
SKY_API int sky_set_work_model(void *workspace, const double *coefficients,
    size_t count, double intercept);
SKY_API int sky_clear_work_model(void *workspace);
#endif
