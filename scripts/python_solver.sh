#!/bin/bash
# Run the Python reference solver (skyscraper_reference.solve_sky).

ROOT_DIR="$(dirname "$(dirname "$(readlink -f "$0")")")"
export PYTHONPATH="$ROOT_DIR/src/python${PYTHONPATH:+:$PYTHONPATH}"

exec python -u -m skyscraper_reference.solve_sky "$@"
