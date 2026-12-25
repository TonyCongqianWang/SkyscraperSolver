# Unique puzzle banks

`size_N.json` contains uniqueness-checked minimal puzzles for sizes 4–9. Each
group includes its canonical solution and an array of locally irreducible
clue/given puzzles.

The files are not in the repository. They are in `puzzle-bank-v1.tar.gz` of the
data release
[puzzle-banks-v2-linear](https://github.com/TonyCongqianWang/SkyscraperSolver/releases/tag/puzzle-banks-v2-linear)
as `unique/v1/minimal/size_N.json`.

Use `bash scripts/generate_unique_banks.sh` to regenerate the current minimal banks
and fill the curated bank. The public website exposes these files under
`/assets/puzzles/unique/v1/minimal/`.
