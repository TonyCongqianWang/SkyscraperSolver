/* Minimal synchronous C API for the WebAssembly worker.
 * Inputs use the same space-separated clue/grid format as the native CLI
 * (core/puzzle_text.h); an empty grid string means no givens.
 * Result: "count|nodes|size|first-solution-row-major-digits|clue-checks|
 * cells-checked",
 * or "ERR:reason".
 * The result is owned by this module and overwritten by the next invocation.
 *
 * Solving goes through the native C ABI (include/skyscraper/solver_api.h)
 * with caller-owned static buffers: no CLI front end, argv or allocation.
 */
#include "skyscraper/solver_api.h"
#include "puzzle_structs.h"
#include "puzzle_text.h"
#include <stdio.h>

#define WEB_MAX_SOLUTIONS 100

static t_solver_state web_workspace;
static t_solution web_scratch[WEB_MAX_SOLUTIONS];
static unsigned char web_grids[WEB_MAX_SOLUTIONS * MAX_CELL_COUNT];
static int web_workspace_ready;
static char result[512];

static int solve_one(int size, char *clues, char *givens, int max_solutions,
        sky_result *row)
{
    sky_batch batch = {0};
    size_t processed = 0;

    if (!web_workspace_ready)
    {
        if (sky_workspace_init(&web_workspace, sizeof(web_workspace)) != 0)
            return -1;
        web_workspace_ready = 1;
    }
    batch.count = 1;
    batch.size = (uint32_t)size;
    batch.max_solutions = (uint64_t)max_solutions;
    batch.workspace = (sky_buffer){&web_workspace, sizeof(web_workspace)};
    batch.scratch = (sky_buffer){web_scratch, sizeof(web_scratch)};
    batch.clues = (sky_buffer){clues, 4 * (size_t)size};
    if (givens)
        batch.givens = (sky_buffer){givens, (size_t)size * (size_t)size};
    batch.results = (sky_buffer){row, sizeof(*row)};
    batch.grids = (sky_buffer){web_grids, sizeof(web_grids)};
    if (sky_solve_batch(&batch, &processed) != 0 || processed != 1)
        return -1;
    return 0;
}

const char *solve_web(const char *clues, const char *grid, int max_solutions)
{
    char clue_values[4 * MAX_SIZE];
    char given_values[MAX_CELL_COUNT];
    char *givens;
    sky_result row = {0};
    int size;
    int i;
    size_t used;

    if (!clues || !grid || max_solutions < 1
        || max_solutions > WEB_MAX_SOLUTIONS) {
        return "ERR:Invalid arguments (solution limit must be 1..100)";
    }
    givens = grid[0] ? given_values : NULL;
    size = puzzle_text_clues(clues, clue_values);
    if (!size || (givens && !puzzle_text_grid(grid, size, givens)))
        return "ERR:Invalid clues or grid (see format instructions)";
    if (solve_one(size, clue_values, givens, max_solutions, &row) != 0
        || row.status == SKY_ERROR)
        return "ERR:Solver workspace exhausted";
    if (row.status == SKY_INVALID)
        return "ERR:Invalid clues or grid (see format instructions)";
    used = (size_t)snprintf(result, sizeof(result), "%llu|%llu|%d|",
        (unsigned long long)row.solutions_found,
        (unsigned long long)row.nodes, size);
    if (row.solutions_found > 0) {
        for (i = 0; i < size * size; ++i)
            result[used++] = (char)('0' + web_grids[i]);
    }
    snprintf(result + used, sizeof(result) - used, "|%llu|%llu",
        (unsigned long long)row.clue_checks,
        (unsigned long long)row.cells_checked);
    return result;
}
