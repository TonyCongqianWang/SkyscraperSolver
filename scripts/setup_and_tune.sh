#!/bin/bash
# Exit on any error
set -e

# Run from anywhere: the packages are found relative to this file, while
# relative paths in the tuner arguments stay relative to the caller's directory.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$root/src/python${PYTHONPATH:+:$PYTHONPATH}"

tuner="skyscraper_tools.tuning.spsa_tune"
if [ "${1:-}" = "--sweep" ]; then
    tuner="skyscraper_tools.tuning.sweep_tune"
    shift
    if [ "$#" -eq 0 ]; then
        python3 -m "$tuner" --help
        exit 2
    fi
fi
# Show help and reject malformed options before doing any compilation.
if [ "$#" -gt 0 ]; then
    for argument in "$@"; do
        if [ "$argument" = "--help" ] || [ "$argument" = "-h" ]; then
            python3 -m "$tuner" "$@"
            exit 0
        fi
    done
    python3 - "$tuner" "$@" <<'PY'
import importlib
import sys

module = importlib.import_module(sys.argv.pop(1))
sys.argv[0] = module.__file__
module.parse_args()
PY
fi

# Tuning runs on the Python interface (src/python/skyscraper_native): no CLI
# binaries, parameter-override builds or instrumented solvers are needed.
echo "=== Building the Python interface libraries ==="
python3 -m skyscraper_native.build

echo "=========================================================="
echo "Setup Complete!"
echo "=========================================================="
echo "Tuning reads the committed puzzle_bank/tuning_data/{le7,s8,s9}.sqlite"
echo "(see docs/development/spsa-workflow.md). With src/python importable (pip install -e ."
echo "or PYTHONPATH=src/python), for example:"
echo "  python3 -m skyscraper_tools.tuning.spsa_tune --size 7 --iterations 100 --log scratch/s7_tune.log"
echo "  python3 -m skyscraper_tools.tuning.spsa_tune --size 8 --iterations 100 --log scratch/s8_tune.log"
echo "  python3 -m skyscraper_tools.tuning.spsa_tune --size 9 --iterations 100 --log scratch/s9_tune.log"
echo "=========================================================="

# --sweep is recognized only in the first argument position.
if [ "$#" -gt 0 ]; then
    echo "Running $tuner with provided arguments..."
    python3 -u -m "$tuner" "$@"
fi
