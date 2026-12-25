#!/usr/bin/env bash
set -euo pipefail

tag="${PUZZLE_BANK_RELEASE_TAG:-puzzle-banks-v2-linear}"
assets=scratch/pages-bank-assets
root=scratch/pages-banks
mkdir -p "$assets"
gh release download "$tag" --repo "$GITHUB_REPOSITORY" \
  --pattern puzzle-bank-v1.tar.gz --pattern puzzle-bank-v2-training.jsonl.gz \
  --pattern puzzle-bank-v3-training.sqlite \
  --dir "$assets" --clobber
PYTHONPATH="$PWD/src/python${PYTHONPATH:+:$PYTHONPATH}" \
  python3 -m skyscraper_tools.puzzle_bank.release_assets stage \
  --assets "$assets" --destination "$root"
printf 'bank_root=%s\n' "$root" >> "$GITHUB_OUTPUT"
