"""Measured benchmark for the verify-and-repair loop.

One command, no setup (works from a clean clone without installing)::

    python bench/run_bench.py

It generates three kinds of specs -- mechanically broken (repair must reach
100), non-mechanical faults (repair must report and leave them alone), and
already-valid specs (verify must pass with zero repair rounds) -- then times
the full verify+repair path and writes results/results.json.

Exit codes CI can trust: 0 only when every expectation held, 1 when a
category scored below 100%, 2 for a bad argument.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import time
from pathlib import Path
from typing import Callable, Dict

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from vc_idias.repair import repair, verify  # noqa: E402

RUBRIC_PATH = ROOT / "rubric.json"


def _market(i: int) -> Dict:
    return {
        "tam_estimate": f"${i + 2}.5B",
        "analysis": (
            "Enterprise teams need automated quality validation "
            f"before production ingestion (case {i})."
        ),
    }


def _tech(i: int) -> Dict:
    return {
        "frontend": "Next.js 14",
        "backend": "Python FastAPI",
        "llm_api": "Claude Sonnet & GPT-4o",
    }


def mechanical_broken(i: int) -> Dict:
    return {
        "title": f"   Bench Venture {i} \n",
        "market_opportunity": _market(i),
        "tech_stack": _tech(i),
    }


def non_mechanical_left_alone(i: int) -> Dict:
    return {
        "title": f"Bench Venture {i}",
        "tech_stack": _tech(i),
        "monetization": {"pricing": "Usage-based tiering"},
        "schema_version": "1.0.0",
        "platform": "web",
        "tags": ["bench", "spec"],
    }


def already_valid(i: int) -> Dict:
    spec = mechanical_broken(i)
    spec["title"] = spec["title"].strip()
    spec["monetization"] = {"tiers": {"starter": {"price_usd": 29}}}
    spec["schema_version"] = "1.0.0"
    spec["platform"] = "web"
    spec["tags"] = ["bench", "spec"]
    return spec


def _expect_mechanical_broken(spec: Dict) -> bool:
    before = verify(spec, rubric=RUBRIC_PATH)
    result = repair(spec, rubric=RUBRIC_PATH, ledger_path=None, max_rounds=3)
    return (
        before.score == 50
        and result.passed
        and result.final_score == 100
        and result.rounds >= 1
    )


def _expect_non_mechanical_left_alone(spec: Dict) -> bool:
    result = repair(spec, rubric=RUBRIC_PATH, ledger_path=None, max_rounds=3)
    return (
        not result.passed
        and result.final_score == 75
        and result.rounds == 0
        and "market_opportunity" not in result.final_spec
        and any("Market" in flag for flag in result.unresolved_flags)
    )


def _expect_already_valid(spec: Dict) -> bool:
    before = verify(spec, rubric=RUBRIC_PATH)
    result = repair(spec, rubric=RUBRIC_PATH, ledger_path=None, max_rounds=3)
    return before.passed and before.score == 100 and result.rounds == 0


CATEGORIES = [
    ("mechanical_broken", mechanical_broken, _expect_mechanical_broken),
    ("non_mechanical_left_alone", non_mechanical_left_alone, _expect_non_mechanical_left_alone),
    ("already_valid", already_valid, _expect_already_valid),
]


def run_benchmark(count: int) -> Dict:
    start = time.perf_counter()
    categories: Dict[str, Dict] = {}
    total = 0
    passed_total = 0
    for name, make, expect in CATEGORIES:
        passed = 0
        for i in range(count):
            if expect(make(i)):
                passed += 1
        categories[name] = {
            "count": count,
            "passed": passed,
            "accuracy": passed / count if count else 0.0,
        }
        total += count
        passed_total += passed
    elapsed = time.perf_counter() - start
    accuracy = passed_total / total if total else 0.0
    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python_version": sys.version.split()[0],
        "count_per_category": count,
        "total": total,
        "passed": passed_total,
        "accuracy": accuracy,
        "elapsed_s": round(elapsed, 4),
        "ops_per_s": round(total / elapsed, 2) if elapsed > 0 else 0.0,
        "categories": categories,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_bench",
        description="Measure verify+repair accuracy and speed over generated specs.",
    )
    parser.add_argument("--count", type=int, default=250, help="Specs per category (default: 250).")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results" / "results.json",
        help="Where to write results JSON (default: results/results.json).",
    )
    args = parser.parse_args(argv)

    if args.count < 1:
        print(
            f"Benchmark count must be at least 1 (got {args.count}).\n"
            "Next: re-run with --count 250, e.g. `python bench/run_bench.py --count 250`.",
            file=sys.stderr,
        )
        return 2

    results = run_benchmark(args.count)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print(
        f"Benchmark: {results['total']} specs ({args.count} per category) "
        f"in {results['elapsed_s']}s = {results['ops_per_s']} ops/s, "
        f"accuracy {results['accuracy']:.1%} ({results['passed']}/{results['total']})"
    )
    for name, stats in results["categories"].items():
        print(f"  {name}: {stats['passed']}/{stats['count']} ({stats['accuracy']:.0%})")
    print(f"Results written to {args.output}")
    return 0 if results["accuracy"] == 1.0 else 1


if __name__ == "__main__":
    sys.exit(main())
