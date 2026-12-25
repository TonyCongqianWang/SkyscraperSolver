# Files for the data release `puzzle-banks-v3`

This folder only carries the files to a machine that may create releases. Remove
it before the pull request is merged, and **squash** the pull request, so that its
174 MB stay out of the history of `main`.

1. `bash release_files/create_draft.sh` joins and checks the bank, downloads the
   archives v1 and v2 and creates the **draft** release. Do not publish it before
   the pull request is merged.
2. Check that the draft has three assets.
3. `git rm -r release_files`, commit and push to the branch of the pull request.
4. After the merge, publish the draft. The website then gets v3 by itself.

## Private bank

It is made separately, takes about as long as the public one (1.5 hours on 4
cores) and must not be committed or uploaded:

```sh
pip install -r src/python/skyscraper_tools/puzzle_data/requirements.txt
export PYTHONPATH=src/python
python -m skyscraper_native.build
public=scratch/release_v3/puzzle-bank-v3-training.sqlite
python -m skyscraper_tools.puzzle_bank.generate private --output scratch/private --public $public
python -m skyscraper_tools.puzzle_bank.generate verify \
  scratch/private/puzzle-bank-v3-multiplayer.sqlite --public $public
```
