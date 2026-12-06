"""
End-to-end tests for the measured benchmark in bench/run_bench.py.

The benchmark is the repo's one number: how many specs the verify-and-repair
loop scores correctly, and how fast, measured with one command.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
BENCH_SCRIPT = REPO_ROOT / "bench" / "run_bench.py"


def _run_bench(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BENCH_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def test_bench_measures_accuracy_and_writes_results(tmp_path: Path):
    out = tmp_path / "results.json"
    res = _run_bench("--count", "5", "--output", str(out))
    assert res.returncode == 0, res.stderr
    assert BENCH_SCRIPT.exists()

    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["total"] == 15
    assert data["accuracy"] == 1.0
    assert data["elapsed_s"] > 0
    assert data["ops_per_s"] > 0

    categories = data["categories"]
    assert set(categories) == {
        "mechanical_broken",
        "non_mechanical_left_alone",
        "already_valid",
    }
    for name, stats in categories.items():
        assert stats["count"] == 5, name
        assert stats["passed"] == 5, name
        assert stats["accuracy"] == 1.0, name


def test_bench_rejects_zero_count_with_next_step(tmp_path: Path):
    res = _run_bench("--count", "0", "--output", str(tmp_path / "results.json"))
    assert res.returncode == 2
    assert "next:" in res.stderr.lower()
