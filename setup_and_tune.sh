#!/bin/bash
# Exit on any error
set -e

# Run from anywhere: the scripts are found relative to this file, while
# relative paths in the tuner arguments stay relative to the caller's directory.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

tuner="$root/python_scripts/spsa_tune.py"
if [ "${1:-}" = "--sweep" ]; then
    tuner="$root/python_scripts/sweep_tune.py"
    shift
    if [ "$#" -eq 0 ]; then
        python3 "$tuner" --help
        exit 2
    fi
fi
# Show help and reject malformed options before doing any compilation.
if [ "$#" -gt 0 ]; then
    for argument in "$@"; do
        if [ "$argument" = "--help" ] || [ "$argument" = "-h" ]; then
            python3 "$tuner" "$@"
            exit 0
        fi
    done
    python3 - "$tuner" "$@" <<'PY'
import importlib.util
import os
import sys

sys.argv[0] = sys.argv.pop(1)
spec = importlib.util.spec_from_file_location("tuner", sys.argv[0])
sys.path.insert(0, os.path.dirname(sys.argv[0]))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.parse_args()
PY
fi

# Tuning runs on the Python interface (python_interface/): no CLI binaries,
# parameter-override builds or instrumented solvers are needed.
echo "=== Building the Python interface libraries ==="
python3 "$root/python_interface/build.py"

echo "=========================================================="
echo "Setup Complete!"
echo "=========================================================="
echo "Tuning reads puzzle_bank/tuning_data/{le7,s8,s9}.sqlite; see"
echo "python_scripts/SPSA_WORKFLOW.md to download or generate them. For example:"
echo "  python3 python_scripts/spsa_tune.py --size 7 --iterations 100 --log scratch/s7_tune.log"
echo "  python3 python_scripts/spsa_tune.py --size 8 --iterations 100 --log scratch/s8_tune.log"
echo "  python3 python_scripts/spsa_tune.py --size 9 --iterations 100 --log scratch/s9_tune.log"
echo "=========================================================="

# --sweep is recognized only in the first argument position.
if [ "$#" -gt 0 ]; then
    echo "Running $tuner with provided arguments..."
    python3 -u "$tuner" "$@"
fi
