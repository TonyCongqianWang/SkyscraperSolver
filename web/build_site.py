#!/usr/bin/env python3
"""Build the complete static website from the staged puzzle banks."""
import argparse
from html import escape
import json
from pathlib import Path

from skyscraper_tools.puzzle_bank.export_api_metadata import export_bank, export_curated
from skyscraper_tools.puzzle_bank.levels import LEVELS as V3_LEVELS
from skyscraper_tools.puzzle_bank.release_assets import V1_LEVELS, V2_LEVELS, V3_ASSET
from endpoint_registry import EndpointRegistry
from solver_assets import register_solver_assets

ROOT = Path(__file__).resolve().parents[1]


def build_site(output, bank_root):
    output = Path(output)
    bank_root = Path(bank_root)
    site = EndpointRegistry(output)
    site.add_page("/", ROOT / "web/home.html", "Homepage")
    site.add_page("/demo/", ROOT / "web/index.html", "WebAssembly solver demo")
    site.add_page("/curated/", ROOT / "web/curated.html", "Curated explorer")

    site.add_asset("/assets/index.json", description="Machine-readable endpoint catalog", kind="json")
    site.add_directory(
        "/assets/solver/", footer=ROOT / "web/solver-description.html"
    )
    solver_tag = register_solver_assets(site, output)
    site.add_asset("/assets/solver/worker.js", ROOT / "web/worker.js",
                   "Worker used by the solver demo", "javascript")
    site.add_asset("/assets/puzzles/puzzles.js", ROOT / "web/puzzles.js",
                   "Client-side random curated puzzle API", "javascript")

    for size in range(4, 10):
        source = bank_root / f"unique/v1/minimal/size_{size}.json"
        try:
            bank = json.loads(source.read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            raise ValueError(f"Unavailable unique puzzle bank: {source}") from exc
        if bank.get("size") != size or not isinstance(bank.get("groups"), list):
            raise ValueError(f"Incorrect unique puzzle bank: {source}")
        site.add_asset(
            f"/assets/puzzles/unique/v1/minimal/size_{size}.json", source,
            f"Unique minimal {size}x{size} puzzles", "json",
        )

    bank_options = []
    for version, levels, label in (("v3", V3_LEVELS, "v3"),
                                   ("v2", V2_LEVELS, "v2 Archive"),
                                   ("v1", V1_LEVELS, "v1 Archive")):
        source = bank_root / "curated" / version
        base = f"assets/puzzles/curated/{version}"
        extension = ".json"
        if version == "v3":
            if not (source / V3_ASSET).is_file():
                continue
            extension = ".json.gz"
            metadata, _ = export_bank(source / V3_ASSET, output / base)
        elif version == "v2" and not (source / "size_4.json").is_file():
            continue
        else:
            metadata, _ = export_curated(source, output / base, version=version, levels=levels)
        bank_options.append(f'<option value="{version}">{label}</option>')
        site.add_asset(f"/{base}/metadata.json",
                       description="Available counts by size and difficulty", kind="json")
        site.add_asset(f"/{base}/statistics.json",
                       description="Percentiles and distribution histograms", kind="json")
        for size, counts in metadata["sizes"].items():
            for level in levels:
                if counts[level]:
                    site.add_asset(
                        f"/{base}/{size}/{level}{extension}",
                        description=f"{size}x{size} {level} curated puzzles ({counts[level]})",
                        kind="json" if extension == ".json" else "gzip",
                    )
    catalog = site.build()
    for page, token, value in (
        ("assets/solver/index.html", "{{SOLVER_TAG}}", escape(solver_tag)),
        ("curated/index.html", "{{BANK_OPTIONS}}", "".join(bank_options)),
    ):
        path = output / page
        html = path.read_text(encoding="utf-8")
        path.write_text(html.replace(token, value), encoding="utf-8")
    return catalog


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "public")
    parser.add_argument("--bank-root", type=Path, required=True,
                        help="Banks staged by web/prepare_puzzle_banks.sh")
    args = parser.parse_args()
    build_site(args.output, args.bank_root)
