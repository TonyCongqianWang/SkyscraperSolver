#!/usr/bin/env bash
# Create the draft release puzzle-banks-v3. Needs an authenticated gh.
set -euo pipefail
cd "$(dirname "$0")"

repo=TonyCongqianWang/SkyscraperSolver
tag=puzzle-banks-v3
# The list has drafts too.
existing="$(gh api --paginate "repos/$repo/releases?per_page=100" \
  --jq ".[] | select(.tag_name == \"$tag\") | .html_url")"
if [[ -n "$existing" ]]; then
  echo "A release or draft $tag already exists: $existing" >&2
  echo "Delete it first if you want to make it again." >&2
  exit 1
fi
out=../scratch/release_v3
mkdir -p "$out"
cat puzzle-bank-v3-training.sqlite.part* > "$out/puzzle-bank-v3-training.sqlite"
gh release download puzzle-banks-v2-linear --repo "$repo" --dir "$out" --clobber \
  --pattern puzzle-bank-v1.tar.gz --pattern puzzle-bank-v2-training.jsonl.gz
cp SHA256SUMS notes.md "$out"
cd "$out"
if command -v sha256sum > /dev/null; then sha256sum -c SHA256SUMS; else shasum -a 256 -c SHA256SUMS; fi
gh release create "$tag" --repo "$repo" --draft --latest=false --target main \
  --title "Public puzzle banks v1, v2 and v3" --notes-file notes.md \
  puzzle-bank-v1.tar.gz puzzle-bank-v2-training.jsonl.gz puzzle-bank-v3-training.sqlite
