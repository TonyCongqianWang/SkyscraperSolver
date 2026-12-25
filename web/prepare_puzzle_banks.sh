#!/usr/bin/env bash
# Download the puzzle banks of a data release and stage them for the website.
# The newest published release is used, unless BANK_TAG names another one.
set -euo pipefail

repo="${GITHUB_REPOSITORY:-TonyCongqianWang/SkyscraperSolver}"
assets=scratch/pages-bank-assets
root=scratch/pages-banks
v3=puzzle-bank-v3-training.sqlite
files=(puzzle-bank-v1.tar.gz puzzle-bank-v2-training.jsonl.gz "$v3")
export PYTHONPATH="$PWD/src/python${PYTHONPATH:+:$PYTHONPATH}"

tag="${BANK_TAG:-}"
if [[ -z "$tag" ]]; then
  tag="$(gh api --paginate --slurp "repos/$repo/releases?per_page=100" |
    python3 -m skyscraper_tools.puzzle_bank.release_assets newest)"
elif [[ "$tag" != puzzle-banks-* ]]; then
  echo "::error::The tag of a data release starts with puzzle-banks-"
  exit 1
fi
echo "Puzzle banks from release $tag"

mkdir -p "$assets"
patterns=()
for file in "${files[@]}"; do
  # A file from another release must not stay.
  rm -f "${assets:?}/${file:?}"
  patterns+=(--pattern "$file")
done
gh release download "$tag" --repo "$repo" "${patterns[@]}" --dir "$assets"
for file in "${files[@]}"; do
  [[ -f "$assets/$file" ]] && continue
  if [[ "$file" == "$v3" && "$tag" == puzzle-banks-v2-linear ]]; then
    echo "::warning::Release $tag has no v3 bank. The site gets v1 and v2 only."
  else
    echo "::error::Release $tag has no file $file"
    exit 1
  fi
done

python3 -m skyscraper_tools.puzzle_bank.release_assets stage \
  --assets "$assets" --destination "$root"
printf 'bank_root=%s\n' "$root" >> "${GITHUB_OUTPUT:-/dev/null}"
