"""Keep the mixed-clue size-9 verification fixture reproducible."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

from skyscraper_tools.verification import verify_consistency as verify

ROOT = Path(__file__).resolve().parents[2]


def test_default_verification_includes_size9():
    with patch.object(verify.sys, "argv", ["verify_consistency.py"]), \
         patch.object(verify.subprocess, "run"), \
         patch.object(verify, "run_solver", side_effect=[
             {"solutions": n} for n in (2, 1, 2, 2)]), \
         patch.object(verify, "verify_file", return_value=True) as check:
        with pytest.raises(SystemExit) as result:
            verify.main()
        assert result.value.code == 0
    assert any(call.args[:2] == (
        ROOT / "puzzle_bank/ci/benchmarkSet9_minimal20.txt",
        ROOT / "puzzle_bank/ci/_num_solutions_benchmarkSet9_minimal20.txt")
        for call in check.call_args_list)


def test_enumeration_reports_failures(tmp_path):
    puzzles = tmp_path / "puzzles.txt"
    puzzles.write_text('"0 0 0 0"\n"0 0 0 0 0 0 0 0"\n')
    for works, status in ((True, 0), (False, 1)):
        solver = tmp_path / "solver"
        solver.write_text(f"""#!{sys.executable}
import sys
if {not works} and sys.argv[-1] == "0 0 0 0":
    sys.exit("Error: broken")
print("Solutions found: 1\\nNodes visited: 1\\nClue checks: 0\\nCells checked: 0")
""")
        solver.chmod(0o755)
        output = tmp_path / f"found_{status}.txt"
        result = subprocess.run(
            [sys.executable, "-m", "skyscraper_tools.verification.enumerate_sols", "--binary",
             str(solver), "--benchmarks", str(puzzles), "--output", str(output), "--workers", "1",
             "--timeout", "30", "--prescreen-timeout", "30"],
            capture_output=True, text=True, timeout=60)
        assert result.returncode == status, result.stderr
        assert len(output.read_text().splitlines()) == 2 - status
        assert ("failed on 1 of 2" in result.stderr) == (not works)


def test_mixed_puzzle_arguments_are_preserved():
    process = Mock(returncode=0)
    process.communicate.return_value = ("Solutions found: 2\nNodes visited: 5\n", "")
    for line, args in [('"1 0 0 0" "1"', ["1 0 0 0", "1"]),
                       ('"1 0 0 0"', ["1 0 0 0"])]:
        with patch.object(verify.subprocess, "Popen", return_value=process) as popen:
            assert verify.run_solver("solver", "-s 0", line)["solutions"] == 2
        assert popen.call_args.args[0] == ["solver", "-s", "0", *args]
    assert "each in quotes" in verify.run_solver("solver", "-s 0", "1 0 0 0")["error"]


@pytest.mark.parametrize("name", [
    "benchmarkSet7_python20", "benchmarkSet8_python20", "benchmarkSet9_minimal20"])
def test_fixture_matches_minimal_sources(name):
    directory = ROOT / "puzzle_bank/ci"
    rows = (directory / f"{name}.txt").read_text().splitlines()
    sources = (directory / f"{name}_sources.txt").read_text().splitlines()
    counts = [int(v) for v in (directory / f"_num_solutions_{name}.txt").read_text().splitlines()]
    records = json.loads((directory / f"{name}.json").read_text())["instances"]
    assert len(rows) == len(sources) == len(counts) == len(records) == 20
    assert len(set(rows)) == 20
    assert len({r["source_id"].split("-p")[0] for r in records}) == 20
    for row, source, count, record in zip(rows, sources, counts, records):
        edges, givens = [list(map(int, arg.split())) for arg in shlex.split(row)]
        clues, source_givens = [list(map(int, arg.split())) for arg in shlex.split(source)]
        size = len(edges) // 4
        assert len(clues) == len(edges) and len(givens) == size * size
        assert givens == source_givens
        removed = record["removed_clue_indices"]
        assert len(removed) == 1
        assert [i for i, (a, b) in enumerate(zip(clues, edges)) if a != b] == removed
        assert all(clues[i] > 0 and edges[i] == 0 for i in removed)
        assert count == record["solutions"] and 2 <= count <= 4
