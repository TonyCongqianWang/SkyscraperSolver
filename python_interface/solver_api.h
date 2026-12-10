#ifndef PYTHON_SOLVER_API_H
#define PYTHON_SOLVER_API_H
#include <stddef.h>
#include <stdint.h>
#if defined(_WIN32)
# define SKY_API __declspec(dllexport)
#else
# define SKY_API __attribute__((visibility("default")))
#endif

/* ABI v2. All buffers are caller-owned, aligned and nonoverlapping.
 * Lengths are bytes. A null optional buffer must have zero length. */
enum sky_status {
    SKY_UNPROCESSED = 0, SKY_COMPLETE = 1, SKY_LIMIT = 2,
    SKY_CANCELLED = 3, SKY_INVALID = 4, SKY_ERROR = 5
};
enum sky_capability { SKY_TUNABLE = 1, SKY_WORK = 2, SKY_MICRO = 4 };
typedef struct {
    uint64_t solutions_found, nodes, main_nodes, setup_ns, solve_ns, stored;
    uint32_t status, reserved;
} sky_result;
typedef struct { void *data; size_t bytes; } sky_buffer;
typedef struct {
    size_t count;
    uint32_t size, timing;
    uint64_t max_solutions;
    sky_buffer workspace, scratch, clues, givens, results, grids, work, micro;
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
SKY_API size_t sky_work_count(void);
SKY_API const char *sky_work_name(size_t index);
SKY_API uint64_t sky_micro_ticks_per_second(void);
/* Initialize once before any solve or stop call on this workspace. */
SKY_API int sky_workspace_init(void *workspace, size_t bytes);
/* The pointer must refer to an initialized workspace. These are atomic
 * operations and may be called concurrently with sky_solve_batch. */
SKY_API void sky_request_stop(void *workspace);
SKY_API void sky_clear_stop(void *workspace);
/* Return 0 on success (including cancellation); -1 on invalid batch.
 * Results of rows not started are marked UNPROCESSED. */
SKY_API int sky_solve_batch(const sky_batch *batch, size_t *processed);

SKY_API size_t sky_parameter_count(void);
SKY_API const char *sky_parameter_name(size_t index);
SKY_API int sky_parameter_integer(size_t index);
SKY_API double sky_parameter_value(size_t index);
SKY_API double sky_parameter_default(size_t index);
/* Apply a complete vector atomically; reset separately to compiled defaults. */
SKY_API int sky_set_parameters(const double *values, size_t count);
SKY_API int sky_reset_parameters(void);
#endif
