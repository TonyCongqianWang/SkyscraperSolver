#!/usr/bin/env python3
"""Run Norminette on directories and fail on anything but a clean result.

Usage: python scripts/check_norminette.py DIR [DIR ...]
(`make norm` passes the CLI dependency closure, SKY_NORM_DIRS in
src/c/components.mk).

Exits non-zero when a file has an Error-level finding, when Norminette
crashes, exits with an unexpected status or prints output that is not the
expected JSON report, or when the report does not cover exactly the .c and .h
files given. Notices (e.g. global variables) are reported but allowed.
"""
import json
from pathlib import Path
import subprocess
import sys


def files_in(directories):
    files = []
    for directory in map(Path, directories):
        if not directory.is_dir():
            raise SystemExit(f"norminette check: {directory} is not a directory")
        files += sorted(path for path in directory.iterdir() if path.suffix in (".c", ".h"))
    if not files:
        raise SystemExit("norminette check: no .c or .h files to check")
    return files


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    files = files_in(argv)
    command = [sys.executable, "-m", "norminette", "-f", "json", *map(str, files)]
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except OSError as error:
        raise SystemExit(f"norminette check: cannot run norminette: {error}")
    # Norminette exits 0 when clean and 1 when it found errors; anything else
    # (or a traceback on stderr) is a checker failure, not a style result.
    if result.returncode not in (0, 1) or "Traceback" in result.stderr:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"norminette check: checker failed (exit {result.returncode})")
    try:
        report = json.loads(result.stdout)
        entries = report["files"]
    except (ValueError, KeyError, TypeError):
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit("norminette check: unreadable norminette output")
    reported = {Path(entry["path"]).resolve(): entry for entry in entries}
    expected = {path.resolve() for path in files}
    if set(reported) != expected or len(entries) != len(files):
        missing = sorted(map(str, expected - set(reported)))
        extra = sorted(map(str, set(reported) - expected))
        raise SystemExit(f"norminette check: report does not match the input files "
                         f"(missing {missing}, unexpected {extra})")
    failures = 0
    notices = 0
    for path in sorted(reported):
        entry = reported[path]
        errors = [item for item in entry.get("errors", []) if item.get("level") != "Notice"]
        notices += len(entry.get("errors", [])) - len(errors)
        if entry.get("status") != "OK" or errors:
            failures += 1
            for item in errors or [{"name": "STATUS", "text": entry.get("status")}]:
                lines = [str(highlight.get("lineno")) for highlight in item.get("highlights", [])]
                print(f"{path}:{','.join(lines) or '?'}: {item.get('name')}: {item.get('text')}")
    if result.returncode != (1 if failures else 0):
        raise SystemExit(f"norminette check: exit status {result.returncode} does not match "
                         f"{failures} failing files")
    print(f"Norminette: {len(files)} files, {failures} with errors, {notices} notices")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
