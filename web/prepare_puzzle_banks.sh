#!/usr/bin/env bash
set -euo pipefail

tag="${PUZZLE_BANK_RELEASE_TAG:-puzzle-banks-v2-linear}"
assets=scratch/pages-bank-assets
root=scratch/pages-banks
mkdir -p "$assets"
patterns=(--pattern puzzle-bank-v1.tar.gz)
stage_options=()
if [[ "${1:-}" == --v1-only ]]; then
  stage_options+=(--v1-only)
else
  patterns+=(--pattern puzzle-bank-v2-training.jsonl.gz)
fi
gh release download "$tag" --repo "$GITHUB_REPOSITORY" "${patterns[@]}" --dir "$assets" --clobber
PYTHONPATH="$PWD/src/python${PYTHONPATH:+:$PYTHONPATH}" \
  python3 -m skyscraper_tools.puzzle_bank.release_assets stage \
  --assets "$assets" --destination "$root" "${stage_options[@]}"
printf 'bank_root=%s\n' "$root" >> "$GITHUB_OUTPUT"
