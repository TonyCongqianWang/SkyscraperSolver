#!/bin/bash
# Compatibility entry point: CI, Kaggle notebooks and existing instructions
# run ./setup_and_tune.sh from the repository root. The script itself is
# scripts/setup_and_tune.sh.
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts/setup_and_tune.sh" "$@"
