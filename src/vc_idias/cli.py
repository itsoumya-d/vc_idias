"""
Thin CLI wrapper over vc_idias rubric inspection, verification, and repair.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .repair import _load_rubric, repair, verify


def _load_json_spec(spec_path: Path) -> Dict[str, Any]:
    if not spec_path.exists():
        raise FileNotFoundError(
            f"Spec file not found: {spec_path}\n"
            f"Next: pass an existing spec JSON path, e.g. `python -m vc_idias verify tests/fixtures/broken_spec.json`."
        )
    try:
        data = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in {spec_path}: {exc}\n"
            f"Next: fix the JSON syntax in {spec_path} and re-run `python -m vc_idias verify {spec_path}`."
        ) from exc
    if not isinstance(data, dict):
        raise ValueError(
            f"Spec in {spec_path} must be a JSON object.\n"
            f"Next: wrap the specification fields in a top-level JSON object and re-run."
        )
    return data


def cmd_rubric(rubric_path: str) -> int:
    cfg = _load_rubric(rubric_path)
    threshold = cfg.get("threshold", 80)
    max_rounds = cfg.get("max_repair_rounds", 3)
    print(f"Rubric threshold: {threshold}/100 | max_repair_rounds: {max_rounds}")
    for chk in cfg.get("checks", []):
        kind = "mechanical" if chk.get("is_mechanical") else "non-mechanical"
        print(f"- {chk['id']} (weight={chk['weight']}, {kind}): {chk['description']}")
    return 0


def cmd_verify(spec_path: Path, rubric_path: str) -> int:
    spec = _load_json_spec(spec_path)
    report = verify(spec, rubric=rubric_path)
    status = "PASSED" if report.passed else "FAILED"
    print(f"Score: {report.score}/{report.threshold} — {status}")
    for chk in report.check_results:
        mark = "PASS" if chk.passed else "FAIL"
        kind = "mechanical" if chk.is_mechanical else "non-mechanical"
        print(f"  [{mark}] {chk.check_id} ({chk.score}/{chk.weight}, {kind}): {chk.reason}")
    return 0 if report.passed else 1


def cmd_repair(
    spec_path: Path,
    rubric_path: str,
    apply: bool,
    ledger_path: Optional[Path],
    output_path: Optional[Path],
    max_rounds: int,
) -> int:
    spec = _load_json_spec(spec_path)
    before_text = json.dumps(spec, indent=2) + "\n"
    effective_ledger = ledger_path if apply else None
    result = repair(
        spec,
        rubric=rubric_path,
        ledger_path=effective_ledger,
        max_rounds=max_rounds,
    )
    after_text = json.dumps(result.final_spec, indent=2) + "\n"
    status = "PASSED" if result.passed else "FAILED"

    print(
        f"Score: {result.initial_score} -> {result.final_score} ({status}) | "
        f"repairs_applied={result.repairs_applied}"
    )
    if result.unresolved_flags:
        print("Unresolved non-mechanical flags (human review required):")
        for flag in result.unresolved_flags:
            print(f"  - {flag}")

    diff_lines = list(
        difflib.unified_diff(
            before_text.splitlines(),
            after_text.splitlines(),
            fromfile=f"{spec_path} (before)",
            tofile=f"{output_path or spec_path} (after)",
            lineterm="",
        )
    )
    if diff_lines:
        print("\n".join(diff_lines))
    else:
        print("No mechanical changes proposed.")

    if not apply:
        print("Dry-run only: no files modified. Request human approval, then re-run with --apply.")
        return 0

    target = output_path or spec_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(after_text, encoding="utf-8")
    print(f"Applied repairs to {target}" + (f" and appended {effective_ledger}" if effective_ledger else ""))
    return 0 if result.passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vc-idias",
        description="Validate and deterministically repair startup specification JSON files.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_rubric = sub.add_parser("rubric", help="Show scoring rubric checks and passing threshold.")
    p_rubric.add_argument("--rubric", default="rubric.json", help="Path to rubric JSON file.")

    p_verify = sub.add_parser("verify", help="Score a spec JSON file read-only.")
    p_verify.add_argument("spec", type=Path, help="Path to spec JSON file.")
    p_verify.add_argument("--rubric", default="rubric.json", help="Path to rubric JSON file.")

    p_repair = sub.add_parser("repair", help="Preview or apply mechanical repairs.")
    p_repair.add_argument("spec", type=Path, help="Path to spec JSON file.")
    p_repair.add_argument("--rubric", default="rubric.json", help="Path to rubric JSON file.")
    mode = p_repair.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview repairs without modifying files (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Write repaired spec to disk and append ledger entry.",
    )
    p_repair.add_argument(
        "--ledger",
        type=Path,
        default=Path("ledger.jsonl"),
        help="JSONL audit ledger path used with --apply (default: ledger.jsonl).",
    )
    p_repair.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output path when --apply is set (defaults to overwriting spec).",
    )
    p_repair.add_argument(
        "--max-rounds",
        type=int,
        default=3,
        help="Maximum repair rounds (default: 3).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "rubric":
            return cmd_rubric(args.rubric)
        if args.command == "verify":
            return cmd_verify(args.spec, args.rubric)
        if args.command == "repair":
            return cmd_repair(
                spec_path=args.spec,
                rubric_path=args.rubric,
                apply=bool(args.apply),
                ledger_path=args.ledger,
                output_path=args.output,
                max_rounds=args.max_rounds,
            )
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 2
