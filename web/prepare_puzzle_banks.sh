#!/usr/bin/env bash
set -euo pipefail

if [[ -n "${PUZZLE_BANK_RELEASE_TAG:-}" ]]; then
  assets=scratch/pages-bank-assets
  root=scratch/pages-banks
  mkdir -p "$assets"
  gh release download "$PUZZLE_BANK_RELEASE_TAG" --repo "$GITHUB_REPOSITORY" \
    --pattern puzzle-bank-v1.tar.gz --pattern puzzle-bank-v2-training.jsonl.gz --dir "$assets"
  python3 -m python_scripts.puzzle_bank.release_assets stage --assets "$assets" --destination "$root"
else
  root=puzzle_bank
  git lfs install --local
  git lfs pull --include="puzzle_bank/unique/v1/minimal/size_*.json,puzzle_bank/curated/v1/size_*.json" --exclude=""
fi
printf 'bank_root=%s\n' "$root" >> "$GITHUB_OUTPUT"
