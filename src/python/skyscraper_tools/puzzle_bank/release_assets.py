"""Stage the public banks for the website from release assets."""

import argparse
from bisect import bisect_left
import gzip
from itertools import groupby
import json
from pathlib import Path
import shutil
import sys
import tarfile

V1_ASSET = "puzzle-bank-v1.tar.gz"
V2_ASSET = "puzzle-bank-v2-training.jsonl.gz"
V3_ASSET = "puzzle-bank-v3-training.sqlite"
# Levels of the archived banks. Their node counts are those of the v1.0.0 solver.
V1_LEVELS = ("very_easy", "easy", "medium", "hard", "very_hard",
             "extreme", "extreme_plus", "extreme_plus_plus")
V2_LEVELS = V1_LEVELS[:6] + tuple(f"extreme_{n}plus" for n in range(1, 6))
V2_ASSET_LEVELS = {"extreme" + "_plus" * n: f"extreme_{n}plus" for n in range(1, 6)}
V2_LIMITS = (25, 50, 100, 200, 400, 1200, 3600, 10800, 32400, 97200)
V2_POLICY = "linear_main_nodes"
V1_FILES = frozenset(
    f"{family}/size_{size}.json"
    for family in ("curated/v1", "unique/v1/minimal")
    for size in range(4, 10)
) | {"curated/v1/statistics.json"}


def newest_release(releases):
    """The tag of the data release that was published last."""
    published = [release for release in releases
                 if release["tag_name"].startswith("puzzle-banks-")
                 and not release["draft"] and not release["prerelease"]]
    if not published:
        raise ValueError("no published data release")
    return max(published, key=lambda release: release["published_at"])["tag_name"]


def pack_v1(bank_root, output):
    output.mkdir(parents=True, exist_ok=True)
    asset = output / V1_ASSET
    pending = asset.with_suffix(".tmp")
    with tarfile.open(pending, "w:gz", compresslevel=4) as archive:
        for name in sorted(V1_FILES):
            path = bank_root / name
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"missing regular bank file: {path}")
            with path.open("rb") as stream:
                if stream.read(8).startswith(b"version "):
                    raise ValueError(f"LFS object is not hydrated: {path}")
            archive.add(path, arcname=name)
    pending.replace(asset)
    return asset


def v2_level(nodes, main_nodes):
    return V2_LEVELS[bisect_left(V2_LIMITS, nodes + 4 * main_nodes)]


def unpack_v1(asset, destination):
    with tarfile.open(asset, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) != len(V1_FILES) or {m.name for m in members} != V1_FILES:
            raise ValueError("unexpected files in the v1 release archive")
        if any(not m.isfile() for m in members):
            raise ValueError("v1 release archive must contain regular files")
        archive.extractall(destination, members=members, filter="data")


def stage_training(asset, destination, quota_config):
    cfg = json.loads(quota_config.read_text(encoding="utf-8"))
    cap = cfg["givens_cap_percent"]
    output = destination / "curated/v2"
    output.mkdir(parents=True, exist_ok=True)
    seen_sizes = []
    with gzip.open(asset, "rt", encoding="utf-8") as stream:
        for size, rows in groupby(map(json.loads, stream), key=lambda row: row["size"]):
            if size != 4 + len(seen_sizes) or size not in range(4, 10):
                raise ValueError(f"unexpected training size: {size}")
            seen_sizes.append(size)
            groups = {tier: [] for tier in V2_LEVELS}
            quotas = cfg["sizes"][str(size)]["training"]
            ids = set()
            for row in rows:
                tier = row.pop("difficulty")
                tier = V2_ASSET_LEVELS.get(tier, tier)
                row.pop("size")
                row["clue_count"] = sum(map(bool, row["clues"]))
                row["given_count"] = sum(map(bool, row["givens"]))
                if (tier not in quotas or row["id"] in ids
                    or not row["id"].startswith("v2:")
                    or len(row["clues"]) != 4 * size or len(row["givens"]) != size * size
                    or len(row["canonical_solution"]) != size * size
                    or row["given_count"] > size * size * cap // 100
                    or v2_level(row["nodes_visited"], row["main_nodes_visited"]) != tier):
                    raise ValueError(f"invalid released training puzzle: {row['id']}")
                ids.add(row["id"])
                row["id"] = row["id"].removeprefix("v2:")
                groups[tier].append(row)
            if len(ids) != sum(quotas.values()):
                raise ValueError(f"wrong number of training puzzles for size {size}")
            payload = dict(schema_version=1, curated_version="v2", size=size,
                           difficulty_policy=V2_POLICY, quotas=quotas,
                           difficulties=groups)
            (output / f"size_{size}.json").write_text(
                json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    if seen_sizes != list(range(4, 10)):
        raise ValueError("incomplete v2 training bank")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("pack-v1")
    pack.add_argument("--bank-root", type=Path, default=Path("puzzle_bank"))
    pack.add_argument("--output", type=Path, required=True)
    stage = commands.add_parser("stage")
    stage.add_argument("--assets", type=Path, required=True)
    stage.add_argument("--destination", type=Path, required=True)
    stage.add_argument("--config", type=Path, default=Path("puzzle_bank/curated/v2/linear-quotas.json"))
    commands.add_parser(
        "newest", help="read pages of GitHub releases from stdin, print the newest data release")
    args = parser.parse_args()
    if args.command == "pack-v1":
        print(pack_v1(args.bank_root, args.output))
    elif args.command == "newest":
        print(newest_release(release for page in json.load(sys.stdin) for release in page))
    else:
        unpack_v1(args.assets / V1_ASSET, args.destination)
        stage_training(args.assets / V2_ASSET, args.destination, args.config)
        target = args.destination / "curated/v3" / V3_ASSET
        target.unlink(missing_ok=True)
        # Only puzzle-banks-v2-linear may lack v3, see web/prepare_puzzle_banks.sh.
        if not (args.assets / V3_ASSET).is_file():
            print(f"no {V3_ASSET}: staged v1 and v2 only", file=sys.stderr)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(args.assets / V3_ASSET, target)


if __name__ == "__main__":
    main()
