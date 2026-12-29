# C API

[`include/skyscraper/solver_api.h`](../../include/skyscraper/solver_api.h) is the
interface to the solver for C and for languages that can call C. The Python
packages and the browser build use it, too. This page shows how to use it; the
comments in the header describe every function and field.

## Example

```c
#include "skyscraper/solver_api.h"
#include <stdio.h>
#include <stdlib.h>

enum { SIZE = 4, MAX_SOLUTIONS = 2 };

static void *allocate(size_t alignment, size_t bytes)
{
    /* aligned_alloc wants a multiple of the alignment. */
    return aligned_alloc(alignment, (bytes + alignment - 1) / alignment * alignment);
}

int main(void)
{
    /* Top, bottom, left, right. 0 is a missing clue. */
    static const uint8_t clues[4 * SIZE] = {
        3, 2, 1, 2,  2, 3, 2, 1,  2, 2, 1, 4,  2, 3, 3, 1};
    static uint8_t grids[MAX_SOLUTIONS * SIZE * SIZE];
    sky_result result;
    sky_batch batch = {0};
    size_t processed;
    size_t workspace_bytes = sky_workspace_size();
    size_t scratch_bytes = sky_scratch_size(MAX_SOLUTIONS);
    void *workspace = allocate(sky_workspace_alignment(), workspace_bytes);
    void *scratch = allocate(sky_scratch_alignment(), scratch_bytes);

    if (!workspace || !scratch
        || sky_workspace_init(workspace, workspace_bytes) != 0)
        return 1;
    batch.count = 1;
    batch.size = SIZE;
    batch.max_solutions = MAX_SOLUTIONS;
    batch.workspace = (sky_buffer){workspace, workspace_bytes};
    batch.scratch = (sky_buffer){scratch, scratch_bytes};
    batch.clues = (sky_buffer){(void *)clues, sizeof(clues)};
    batch.results = (sky_buffer){&result, sizeof(result)};
    batch.grids = (sky_buffer){grids, sizeof(grids)};
    if (sky_solve_batch(&batch, &processed) != 0)
        return 1;
    if (result.status == SKY_COMPLETE && result.solutions_found == 1)
        puts("The puzzle has exactly one solution:");
    for (size_t i = 0; result.stored && i < SIZE * SIZE; ++i)
        printf("%d%c", grids[i], i % SIZE == SIZE - 1 ? '\n' : ' ');
    free(scratch);
    free(workspace);
    return 0;
}
```

There is no separate library to install. Compile the solver's sources with your
program, here `example.c` in the root of the repository:

```sh
dirs="core parameters search_control instrumentation interfaces/native"
cc -O3 -flto -Iinclude $(for d in $dirs; do printf ' -Isrc/c/%s' "$d"; done) \
  -o example example.c $(for d in $dirs; do printf ' src/c/%s/*.c' "$d"; done)
```

To load a shared library from another language, use the ones that
`python -m skyscraper_native.build` writes to `src/python/skyscraper_native/build/`.
`native_fixed` is the plain solver.

## Workspace

A workspace is one instance of the solver. The caller allocates it, with the size
and alignment that the library asks for, and calls `sky_workspace_init` once. It
can then be used for any number of calls and puzzles of all sizes.

Different workspaces can be used in different threads at the same time. A single
one must not be used by two calls at once, except to stop a search.

## Batches

`sky_solve_batch` solves `count` puzzles of the same size. All memory belongs to the
caller. Set the fields that you do not need to zero, as `{0}` does.

| Buffer | Contents per puzzle | |
|---|---|---|
| `workspace` | one for the whole batch | required |
| `scratch` | one for the whole batch, `sky_scratch_size(max_solutions)` bytes | required |
| `clues` | 4 × size bytes | required |
| `givens` | size × size bytes, row by row | optional |
| `results` | one `sky_result` | required |
| `grids` | max(1, `max_solutions`) grids of size × size bytes; `stored` of the result tells how many are filled | optional |
| `domains` | size × size `uint16_t`, bit v - 1 for value v; only with `max_solutions` 0 | optional |
| `budgets` | one `sky_budget` | optional |
| `work`, `micro` | counters for calibration, only in libraries built for it | optional |

The call returns 0 if it ran and -1 if the batch itself is invalid, for example if a
buffer is too small. Then no puzzle was solved. What happened to each puzzle is in
the `status` of its result:

| Status | Meaning |
|---|---|
| `SKY_COMPLETE` | The search ended, and the number of solutions is exact. |
| `SKY_LIMIT` | `max_solutions` were found. There may be more. |
| `SKY_INVALID` | Clues or givens are out of range or contradict the rules at once. |
| `SKY_TIMEOUT` | A budget was used up. |
| `SKY_CANCELLED` | Another thread stopped the search. |
| `SKY_OUT_OF_MEMORY` | There was no room for more solutions; only possible with `resize`. |
| `SKY_ERROR` | The clock failed. |
| `SKY_UNPROCESSED` | The batch was stopped before this puzzle. |

A search that stops early keeps the solutions it has found.

With a high `max_solutions` the scratch gets large, as it has room for all of them.
For a single puzzle, set `resize` to a function like `realloc` instead. The scratch
can then start small and grows with the solutions, which are in it after the call.

## Stopping a search

- **From another thread:** `sky_request_stop` ends the running batch soon. The
  request stays in force until `sky_clear_stop`, so call that before the next batch.
  This is also the way to limit the time, as the solver has no limit in real time.
- **After a number of guesses:** set `main_node_limit` in the budget of a puzzle. The
  result is the same on every machine.

## Compatibility

The interface can change between releases. If you load a library at run time, compare
`sky_abi_version()` with the version in the comments of the header you wrote your
code for, and `sky_result_size()`, `sky_batch_size()` and `sky_budget_size()` with
your structures.

Parameters (`sky_parameter_*`, `sky_set_parameters`) are implemented in
`src/c/interfaces/python/` and can only be changed in the tunable libraries, see
[Solver parameters](../development/parameters.md).
