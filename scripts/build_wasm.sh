#!/usr/bin/env bash
# Build the browser (Emscripten) solver of a source checkout.
#
# Usage: scripts/build_wasm.sh [CHECKOUT] [OUTPUT_JS]
#   CHECKOUT   source tree to build (default: this repository)
#   OUTPUT_JS  loader to write, relative to the caller's directory
#              (default: CHECKOUT/web/solver.js); the .wasm goes beside it, and
#              solver-nosimd.wasm where the checkout has the SIMD build.
#
# The website also builds published release tags. Their layout decides the
# source selection: checkouts with src/c/components.mk use `make wasm`;
# earlier (flat src/) releases use the command they were published with.
# The flat releases have no SIMD build.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
checkout="$(cd "${1:-$here/..}" && pwd)"
output="${2:-$checkout/web/solver.js}"
mkdir -p "$(dirname "$output")"
output="$(cd "$(dirname "$output")" && pwd)/$(basename "$output")"
cd "$checkout"

if [[ -f src/c/components.mk ]]; then
  make --no-print-directory wasm WASM_OUTPUT="$output"
else
  # Pre-restructure layout. The CLI entry point and its environment reader
  # (src/cli_env.c) are never linked into the browser solver.
  emcc -O3 -flto -Isrc $(ls src/*.c | grep -v -x -e src/main.c -e src/cli_env.c) web/wasm_api.c \
    -s INVOKE_RUN=0 -s MODULARIZE=1 \
    -s EXPORT_NAME=createSkyscraperSolver \
    -s EXPORTED_FUNCTIONS='["_solve_web"]' \
    -s EXPORTED_RUNTIME_METHODS='["ccall"]' \
    -s ALLOW_MEMORY_GROWTH=1 -s INITIAL_MEMORY=67108864 \
    -o "$output"
fi
