"""Small fixture checks for the static website registry and curated exporter."""
import gzip
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from skyscraper_tools.puzzle_bank.export_api_metadata import export_bank, export_curated
from skyscraper_tools.puzzle_bank.levels import LEVELS as V3_LEVELS, RATING
from skyscraper_tools.puzzle_bank.release_assets import (
    V1_ASSET, V1_FILES, V1_LEVELS as LEVELS, V2_ASSET, V3_ASSET, pack_v1, stage_training)
from web.endpoint_registry import EndpointRegistry
from web.solver_assets import register_solver_assets

ROOT = Path(__file__).resolve().parents[2]
QUOTAS = {"givens_cap_percent": 40,
          "sizes": {str(n): {"training": {"very_easy": 1}} for n in range(4, 10)}}
TRAINING = [dict(id=f"v2:sample-{n}", size=n, difficulty="very_easy",
                 clues=[0] * (4 * n), givens=[0] * (n * n), canonical_solution=[1] * (n * n),
                 nodes_visited=1, main_nodes_visited=1) for n in range(4, 10)]
# Stands in for gh: the releases are in releases.json, their files in releases/TAG.
FAKE_GH = '''#!{python}
import argparse, json, pathlib, shutil, sys
root = pathlib.Path({root!r})
if sys.argv[1] == "api":
    assert sys.argv[2:] == ["--paginate", "--slurp", "repos/owner/name/releases?per_page=100"]
    # One release on each page.
    print(json.dumps([[release] for release in json.loads((root / "releases.json").read_text())]))
else:
    assert sys.argv[1:3] == ["release", "download"]
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("--repo")
    parser.add_argument("--dir", type=pathlib.Path)
    parser.add_argument("--pattern", action="append")
    args = parser.parse_args(sys.argv[3:])
    for file in (root / "releases" / args.tag).iterdir():
        if file.name in args.pattern:
            shutil.copy(file, args.dir)
'''


def write_training(path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        stream.writelines(json.dumps(row) + "\n" for row in rows)


@unittest.skipIf(os.name == "nt", "needs bash")
class PreparePuzzleBanksTests(unittest.TestCase):
    """Runs web/prepare_puzzle_banks.sh with a stand-in for gh."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        (root / "src").symlink_to(ROOT / "src")
        config = root / "puzzle_bank/curated/v2/linear-quotas.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps(QUOTAS))
        (root / "bin").mkdir()
        gh = root / "bin/gh"
        gh.write_text(FAKE_GH.format(python=sys.executable, root=str(root)))
        gh.chmod(0o755)
        for name in V1_FILES:
            path = root / "v1" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")
        pack_v1(root / "v1", root / "files")
        write_training(root / "files" / V2_ASSET, TRAINING)
        (root / "files" / V3_ASSET).write_bytes(b"v3")
        self.releases = []
        self.release("puzzle-banks-v2-linear", 1, files=(V1_ASSET, V2_ASSET))
        self.release("v1.1.0", 9, files=())

    def release(self, tag, day, *, files=(V1_ASSET, V2_ASSET, V3_ASSET),
                draft=False, prerelease=False):
        self.releases.insert(0, dict(
            tag_name=tag, draft=draft, prerelease=prerelease,
            published_at=None if draft else f"2026-01-{day:02}T00:00:00Z"))
        folder = self.root / "releases" / tag
        folder.mkdir(parents=True)
        for name in files:
            (folder / name).write_bytes((self.root / "files" / name).read_bytes())

    def prepare(self, tag=""):
        """Run the script. Returns its exit code, its output and whether v3 is staged."""
        (self.root / "releases.json").write_text(json.dumps(self.releases))
        output = self.root / "output"
        output.write_text("")
        environment = dict(
            os.environ, PATH=f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}", BANK_TAG=tag,
            GITHUB_REPOSITORY="owner/name", GITHUB_OUTPUT=str(output),
            PUZZLE_BANK_RELEASE_TAG="puzzle-banks-not-used")
        run = subprocess.run(["bash", str(ROOT / "web/prepare_puzzle_banks.sh")], cwd=self.root,
                             env=environment, text=True, capture_output=True)
        done = output.read_text() == "bank_root=scratch/pages-banks\n"
        self.assertEqual(done, run.returncode == 0, run.stderr)
        staged = self.root / "scratch/pages-banks/curated/v3" / V3_ASSET
        return run.returncode, run.stdout + run.stderr, staged.is_file()

    def test_only_the_old_release(self):
        code, output, v3 = self.prepare()
        self.assertEqual((code, v3), (0, False), output)
        self.assertIn("from release puzzle-banks-v2-linear\n", output)
        self.assertIn("::warning::", output)

    def test_newer_release_with_v3_is_chosen(self):
        self.release("puzzle-banks-v3", 3)
        self.releases.reverse()  # The date counts, not the order of the list.
        code, output, v3 = self.prepare()
        self.assertEqual((code, v3), (0, True), output)
        self.assertIn("from release puzzle-banks-v3\n", output)
        self.assertNotIn("::warning::", output)

    def test_drafts_and_prereleases_are_ignored(self):
        self.release("puzzle-banks-v3", 3, draft=True)
        self.release("puzzle-banks-v4", 4, prerelease=True)
        code, output, _ = self.prepare()
        self.assertEqual(code, 0, output)
        self.assertIn("from release puzzle-banks-v2-linear\n", output)

    def test_no_data_release_fails(self):
        self.releases = [entry for entry in self.releases if entry["tag_name"] == "v1.1.0"]
        code, output, _ = self.prepare()
        self.assertNotEqual(code, 0)
        self.assertIn("no published data release", output)

    def test_missing_file_fails(self):
        for day, missing in enumerate((V1_ASSET, V2_ASSET, V3_ASSET), 3):
            with self.subTest(missing=missing):
                self.release(f"puzzle-banks-{day}", day,
                             files={V1_ASSET, V2_ASSET, V3_ASSET} - {missing})
                code, output, _ = self.prepare()
                self.assertNotEqual(code, 0)
                self.assertIn(f"::error::Release puzzle-banks-{day} has no file {missing}", output)

    def test_explicit_tag_is_used_and_stale_files_are_removed(self):
        self.release("puzzle-banks-v3", 3)
        self.assertTrue(self.prepare()[2])
        other = self.root / "scratch/pages-bank-assets/other.txt"
        other.write_text("kept")
        code, output, v3 = self.prepare("puzzle-banks-v2-linear")
        self.assertEqual((code, v3), (0, False), output)
        self.assertIn("from release puzzle-banks-v2-linear\n", output)
        self.assertTrue(other.is_file())
        self.assertNotEqual(self.prepare("v1.1.0")[0], 0)


class StaticAssetsTests(unittest.TestCase):
    def test_release_training_stage_checks_density_and_exports_v2(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            asset = root / "training.jsonl.gz"
            config = root / "quotas.json"
            config.write_text(json.dumps(QUOTAS))
            write_training(asset, TRAINING)
            stage_training(asset, root / "bank", config)
            source = root / "bank/curated/v2"
            bank = json.loads((source / "size_4.json").read_text())
            dest = root / "site"
            export_curated(source, dest, version="v2", levels=tuple(bank["difficulties"]))
            shard = json.loads((dest / "4/very_easy.json").read_text())
            self.assertEqual(shard["curated_version"], "v2")
            self.assertEqual(shard["puzzles"][0]["id"], "sample-4")

            write_training(asset, [{**TRAINING[0], "givens": [1] * 16}, *TRAINING[1:]])
            with self.assertRaisesRegex(ValueError, "invalid released training puzzle"):
                stage_training(asset, root / "bank", config)

    def test_v3_bank_is_exported_and_the_private_part_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            square = [1, 2, 3, 4, 2, 3, 4, 1, 3, 4, 1, 2, 4, 1, 2, 3]
            clues = [4, 3, 2, 1, 1, 2, 2, 2, 4, 3, 2, 1, 1, 2, 2, 2]
            shown = [1] + [0] * 15 + [0, 1] + [0] * 14

            def pack(values, bits):
                total = sum(value << bits * index for index, value in enumerate(values))
                return total.to_bytes((len(values) * bits + 7) // 8, "little")

            def write(split):
                path = root / f"{split}.sqlite"
                with sqlite3.connect(path) as bank:
                    bank.execute("CREATE TABLE meta (key, value)")
                    bank.execute("CREATE TABLE squares (id, split, size, square, clues)")
                    bank.execute("CREATE TABLE puzzles (square_id, mask_index, mask, level, points,"
                                 " nodes, clue_checks, cells_checked)")
                    bank.executemany("INSERT INTO meta VALUES (?, ?)", [
                        (key, json.dumps(value)) for key, value in dict(
                            format="skyscraper_puzzle_bank", format_version=1, split=split,
                            bits_per_value=4, levels=V3_LEVELS, rating=RATING).items()])
                    bank.execute("INSERT INTO squares VALUES (7, ?, 4, ?, ?)",
                                 (split, pack(square, 4), pack(clues, 4)))
                    bank.execute("INSERT INTO puzzles VALUES (7, 1, ?, 11, 3500, 5, 6, 7)",
                                 (pack(shown, 1),))
                bank.close()
                return path

            metadata, stats = export_bank(write("training"), root / "site")
            self.assertEqual(len(metadata["difficulties"]), 50)
            self.assertEqual(metadata["sizes"]["4"]["medium_2"], 1)
            self.assertEqual(sum(metadata["sizes"]["9"].values()), 0)
            shard = json.loads(gzip.decompress((root / "site/4/medium_2.json.gz").read_bytes()))
            self.assertEqual(shard["puzzles"], [{
                "id": "7-1", "clues": [4] + [0] * 15, "givens": [0, 2] + [0] * 14,
                "canonical_solution": square, "points": 3500, "nodes_visited": 5,
                "clue_checks": 6, "cells_checked": 7, "clue_count": 1, "given_count": 1}])
            self.assertEqual(stats["details"]["all"]["medium_2"]["metrics"]["points"]["p50"], 3500)
            with self.assertRaisesRegex(ValueError, "only the training bank"):
                export_bank(write("multiplayer"), root / "private")

            # An error or a wrong path must not cost the earlier export or the source.
            before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
            private, training = root / "multiplayer.sqlite", root / "training.sqlite"
            for source, destination, error in (
                    (private, root / "site", ValueError), (root / "missing", root / "site", OSError),
                    (training, root, ValueError), (training, training, ValueError),
                    (training, private, OSError)):
                with self.subTest(source=source, destination=destination), \
                        self.assertRaises(error):
                    export_bank(source, destination)
            self.assertEqual(before, {path: path.read_bytes() for path in root.rglob("*")
                                      if path.is_file()})
            self.assertFalse((root / "private").exists())
            with self.assertRaisesRegex(ValueError, "delete its source"):
                export_bank(training, root)

            # The two renames of the swap, and Ctrl-C right after the first.
            rename = Path.rename
            for error in (OSError, KeyboardInterrupt):
                for failing, after in ((1, False), (1, True), (2, False)):
                    calls = []

                    def interrupted(path, target):
                        calls.append(path)
                        if len(calls) == failing and not after:
                            raise error
                        rename(path, target)
                        if len(calls) == failing:
                            raise error

                    with self.subTest(error=error, failing=failing, after=after), \
                            mock.patch.object(Path, "rename", interrupted), \
                            self.assertRaises(error):
                        export_bank(training, root / "site")
                    self.assertEqual(before, {path: path.read_bytes() for path in root.rglob("*")
                                              if path.is_file()})

    def test_solver_versions_are_registered_and_required(self):
        for channels in [("release",), ("prerelease",), ("release", "prerelease")]:
            with self.subTest(channels=channels), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                assets = root / "assets/solver"
                assets.mkdir(parents=True)
                manifest = {"default": channels[0], "versions": [
                    {"id": channel, "tag": "v1.0.0", "prerelease": channel == "prerelease",
                     "path": f"{channel}/solver.js"} for channel in channels
                ]}
                (assets / "versions.json").write_text(json.dumps(manifest))
                for directory in (assets, *(assets / channel for channel in channels)):
                    directory.mkdir(exist_ok=True)
                    (directory / "solver.js").write_text("// test fixture")
                    (directory / "solver.wasm").write_bytes(b"\x00asm")
                site = EndpointRegistry(root)
                site.add_asset("/assets/index.json", kind="json")
                self.assertEqual(register_solver_assets(site, root), "v1.0.0")
                catalog = site.build()
                routes = {entry["path"] for entry in catalog["endpoints"]}
                self.assertIn("/assets/solver/versions.json", routes)
                for channel in channels:
                    self.assertIn(f"/assets/solver/{channel}/solver.wasm", routes)
                self.assertEqual(json.loads((assets / "versions.json").read_text()), manifest)
                # A missing version binary must prevent publishing a broken option.
                (assets / channels[-1] / "solver.wasm").unlink()
                with self.assertRaisesRegex(FileNotFoundError, "solver.wasm"):
                    site.build()

    def test_preview_solver_gets_development_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            site = EndpointRegistry(root)
            site.add_asset("/assets/index.json", kind="json")
            self.assertEqual(register_solver_assets(site, root), "Development build")
            manifest = json.loads((root / "assets/solver/versions.json").read_text())
            self.assertEqual(manifest["default"], "development")
            self.assertEqual(manifest["versions"][0]["path"], "solver.js")

    def test_shards_and_statistics(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, destination = root / "input", root / "output"
            source.mkdir()
            for size in range(4, 10):
                buckets = {level: [] for level in LEVELS}
                if size in (4, 7):
                    level = "easy" if size == 4 else "extreme_plus"
                    buckets[level] = [
                        {"id": "a", "clues": [0] * (4 * size),
                         "givens": [0] * (size * size),
                         "canonical_solution": [1] * (size * size),
                         "nodes_visited": 10, "main_nodes_visited": 1,
                         "clue_count": 0, "given_count": 0},
                        {"id": "b", "clues": [1] * (4 * size),
                         "givens": [1] * (size * size),
                         "canonical_solution": [1] * (size * size),
                         "nodes_visited": 30, "main_nodes_visited": 3,
                         "clue_count": 4 * size, "given_count": size * size},
                    ]
                bank = {"schema_version": 1, "size": size,
                        "curated_version": "v2", "source_bank": "unique/v3/minimal",
                        "difficulty_policy": "main_node_override_v2",
                        "quotas": {level: 0 for level in LEVELS},
                        "difficulties": buckets}
                (source / f"size_{size}.json").write_text(json.dumps(bank))
            metadata, stats = export_curated(source, destination)
            self.assertEqual(metadata["sizes"]["4"]["easy"], 2)
            self.assertEqual(metadata["sizes"]["7"]["extreme_plus"], 2)
            self.assertFalse((destination / "4" / "hard.json").exists())
            shard = json.loads((destination / "7" / "extreme_plus.json").read_text())
            self.assertEqual(shard["curated_version"], "v1")
            self.assertEqual(shard["source_bank"], "unique/v1/minimal")
            self.assertEqual(shard["puzzles"][0]["id"], "a")
            dist = stats["details"]["4"]["easy"]["metrics"]["nodes_visited"]
            self.assertEqual(dist["p50"], 20)
            self.assertEqual(dist["min"], 10)
            self.assertEqual(dist["max"], 30)
            self.assertEqual(sum(dist["histogram"]), 2)

            # A new export replaces all files. A failed one changes nothing.
            (destination / "stale").touch()
            export_curated(source, destination)
            self.assertFalse((destination / "stale").exists())
            before = sorted(root.rglob("*"))
            with self.assertRaisesRegex(ValueError, "delete its source"):
                export_curated(source, source)
            (source / "size_9.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Invalid curated bank"):
                export_curated(source, destination)
            self.assertEqual(sorted(root.rglob("*")), before)
            self.assertEqual(stats["details"]["all"]["easy"]["count"], 2)
            self.assertEqual(stats["details"]["7"]["extreme_plus"]["metrics"]["given_count"]["max"], 49)

    def test_solver_index_description_is_generated_and_escaped(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            worker = root / "worker.js"
            worker.write_text("// a worker")
            site = EndpointRegistry(root / "public")
            site.add_page("/", None)
            site.add_asset("/assets/index.json", description="Catalog", kind="json")
            footer = root / "solver-description.html"
            footer.write_text('<section><h2>Using the solver</h2>'
                              '<p>Call <code>solve_web</code>.</p></section>')
            site.add_directory("/assets/solver/", footer=footer)
            site.add_asset("/assets/solver/worker.js", worker,
                           "Demo worker", kind="javascript")
            with self.assertRaises(ValueError):
                site.add_directory("/assets/solver/", "Duplicate")
            site.build()
            listing = (root / "public/assets/index.html").read_text()
            index = (root / "public/assets/solver/index.html").read_text()
            self.assertIn('<a href="solver/">solver/</a>', listing)
            self.assertNotIn("Using the solver", listing)
            self.assertNotIn("solve_web", listing)
            self.assertIn("Index of /assets/solver/", index)
            self.assertIn("worker.js", index)
            self.assertIn("Demo worker", index)
            self.assertIn("<h2>Using the solver</h2>", index)
            self.assertIn("<code>solve_web</code>", index)
            self.assertLess(index.index('href="worker.js"'),
                            index.index("<h2>Using the solver</h2>"))

    def test_registry_generates_nested_indexes_and_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "puzzle.json"
            source.write_text('{"ok":true}')
            site = EndpointRegistry(root / "public")
            site.add_page("/", None, "Home")
            site.add_asset("/assets/index.json", description="Catalog", kind="json")
            site.add_asset("/assets/puzzles/curated/v1/4/easy.json", source,
                           "4x4 easy", kind="json")
            with self.assertRaises(ValueError):
                site.add_asset("/assets/puzzles/curated/v1/4/easy.json", source)
            with self.assertRaises(ValueError):
                site.add_asset("/assets/puzzles/../other.json", source)
            catalog = site.build()
            self.assertEqual(len(catalog["endpoints"]), 2)
            for path in ("index.html", "assets/index.html", "assets/puzzles/index.html",
                         "assets/puzzles/curated/v1/4/index.html",
                         "assets/index.json", "assets/puzzles/curated/v1/4/easy.json"):
                self.assertTrue((root / "public" / path).is_file(), path)
            self.assertIn("easy.json", (root / "public/assets/puzzles/curated/v1/4/index.html").read_text())
            self.assertEqual(json.loads((root / "public/assets/index.json").read_text())["schema_version"], 1)


if __name__ == "__main__":
    unittest.main()
