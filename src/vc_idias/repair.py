"""
Core evaluation, scoring, rubric validation, and iterative repair loop engine.
"""

from __future__ import annotations

import copy
import datetime
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


@dataclass
class CheckResult:
    check_id: str
    name: str
    passed: bool
    weight: int
    score: int
    is_mechanical: bool
    reason: str


@dataclass
class EvaluationReport:
    score: int
    threshold: int
    passed: bool
    check_results: List[CheckResult] = field(default_factory=list)

    @property
    def failed_checks(self) -> List[CheckResult]:
        return [c for c in self.check_results if not c.passed]

    @property
    def mechanical_failures(self) -> List[CheckResult]:
        return [c for c in self.check_results if not c.passed and c.is_mechanical]

    @property
    def non_mechanical_failures(self) -> List[CheckResult]:
        return [c for c in self.check_results if not c.passed and not c.is_mechanical]


@dataclass
class RepairResult:
    final_spec: Dict[str, Any]
    rounds: int
    initial_score: int
    final_score: int
    passed: bool
    repairs_applied: List[str]
    unresolved_flags: List[str]
    ledger_entries: List[Dict[str, Any]]


def _load_rubric(rubric: Union[dict, str, Path]) -> dict:
    if isinstance(rubric, dict):
        return rubric
    path = Path(rubric)
    if not path.is_absolute() and not path.exists():
        # Check parent directories or repo root
        candidates = [
            path,
            Path(__file__).resolve().parent.parent.parent / rubric,
            Path(__file__).resolve().parent / rubric,
        ]
        for c in candidates:
            if c.exists():
                path = c
                break
    if not path.exists():
        raise FileNotFoundError(f"Rubric file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify(spec: Dict[str, Any], rubric: Union[dict, str, Path] = "rubric.json") -> EvaluationReport:
    """
    Evaluates a startup idea specification against the defined rubric.
    Computes a score from 0 to 100 based on weighted checks.
    """
    rubric_cfg = _load_rubric(rubric)
    threshold = rubric_cfg.get("threshold", 80)
    checks = rubric_cfg.get("checks", [])

    results: List[CheckResult] = []
    total_score = 0

    for chk in checks:
        cid = chk["id"]
        cname = chk["name"]
        weight = chk["weight"]
        is_mech = chk.get("is_mechanical", False)

        passed = False
        reason = ""

        if cid == "title_format":
            title = spec.get("title")
            if isinstance(title, str) and len(title.strip()) >= 3 and title == title.strip():
                passed = True
                reason = "Valid title format"
            else:
                passed = False
                reason = "Title is missing, unstripped, or too short"

        elif cid == "market_opportunity":
            mkt = spec.get("market_opportunity")
            if isinstance(mkt, dict) and mkt.get("tam_estimate") and len(str(mkt.get("analysis", ""))) >= 20:
                passed = True
                reason = "Market opportunity and TAM analysis present"
            else:
                passed = False
                reason = "Incomplete market opportunity or missing TAM analysis"

        elif cid == "tech_feasibility":
            tech = spec.get("tech_stack")
            if isinstance(tech, dict) and tech.get("llm_api") and tech.get("backend") and tech.get("frontend"):
                passed = True
                reason = "Tech stack specifies frontend, backend, and LLM APIs"
            else:
                passed = False
                reason = "Missing core technology components or LLM architecture"

        elif cid == "monetization_structure":
            mon = spec.get("monetization")
            if isinstance(mon, dict) and (mon.get("tiers") or mon.get("pricing") or mon.get("transaction_fee")):
                passed = True
                reason = "Structured monetization model provided"
            else:
                passed = False
                reason = "Missing monetization structure or pricing definition"

        elif cid == "required_metadata":
            schema_v = spec.get("schema_version")
            platform = spec.get("platform")
            tags = spec.get("tags")
            if schema_v and platform in ("mobile", "web", "cross-platform") and isinstance(tags, list) and len(tags) > 0:
                passed = True
                reason = "Required metadata fields and tags present"
            else:
                passed = False
                reason = "Missing schema_version, invalid platform, or empty tags"

        else:
            # Fallback generic check
            field_val = spec.get(cid)
            passed = bool(field_val)
            reason = "Field present" if passed else f"Field {cid} missing"

        earned = weight if passed else 0
        total_score += earned
        results.append(
            CheckResult(
                check_id=cid,
                name=cname,
                passed=passed,
                weight=weight,
                score=earned,
                is_mechanical=is_mech,
                reason=reason,
            )
        )

    return EvaluationReport(
        score=total_score,
        threshold=threshold,
        passed=total_score >= threshold,
        check_results=results,
    )


def repair(
    spec: Dict[str, Any],
    rubric: Union[dict, str, Path] = "rubric.json",
    ledger_path: Optional[Union[str, Path]] = "ledger.jsonl",
    max_rounds: int = 3,
) -> RepairResult:
    """
    Applies deterministic mechanical repairs up to max_rounds (default 3).
    Re-runs verify after each round, logs to ledger, and leaves non-mechanical faults alone.
    """
    current_spec = copy.deepcopy(spec)
    initial_report = verify(current_spec, rubric)
    initial_score = initial_report.score

    repairs_applied: List[str] = []
    ledger_entries: List[Dict[str, Any]] = []

    round_idx = 0
    current_report = initial_report

    while round_idx < max_rounds and not current_report.passed:
        mech_fails = current_report.mechanical_failures
        if not mech_fails:
            # No mechanical errors left to fix automatically
            break

        round_idx += 1
        round_repairs: List[str] = []
        score_before = current_report.score

        for failure in mech_fails:
            cid = failure.check_id
            if cid == "title_format":
                raw_title = str(current_spec.get("title", "Untitled Venture"))
                cleaned = raw_title.strip()
                if not cleaned:
                    cleaned = "Autonomous Venture Initiative"
                current_spec["title"] = cleaned
                round_repairs.append("title_format")

            elif cid == "monetization_structure":
                if not isinstance(current_spec.get("monetization"), dict):
                    current_spec["monetization"] = {}
                mon = current_spec["monetization"]
                if not (mon.get("tiers") or mon.get("pricing") or mon.get("transaction_fee")):
                    mon["tiers"] = {
                        "starter": {"price_usd": 29, "features": ["Core Automation", "API Access"]},
                        "enterprise": {"price_usd": 199, "features": ["Dedicated Agent Engine", "SLA"]},
                    }
                round_repairs.append("monetization_structure")

            elif cid == "required_metadata":
                if not current_spec.get("schema_version"):
                    current_spec["schema_version"] = "1.0.0"
                if current_spec.get("platform") not in ("mobile", "web", "cross-platform"):
                    current_spec["platform"] = "web"
                if not isinstance(current_spec.get("tags"), list) or len(current_spec["tags"]) == 0:
                    current_spec["tags"] = ["ai-agent", "saas", "automation"]
                round_repairs.append("required_metadata")

        repairs_applied.extend(round_repairs)

        # Re-evaluate
        current_report = verify(current_spec, rubric)
        score_after = current_report.score

        unresolved = [f.check_id for f in current_report.non_mechanical_failures]
        entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "round": round_idx,
            "score_before": score_before,
            "score_after": score_after,
            "repairs_applied": round_repairs,
            "unresolved_flags": unresolved,
        }
        ledger_entries.append(entry)

        if ledger_path:
            lp = Path(ledger_path)
            lp.parent.mkdir(parents=True, exist_ok=True)
            with lp.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps(entry) + "\n")

    unresolved_final = [f"{f.name}: {f.reason}" for f in current_report.non_mechanical_failures]

    return RepairResult(
        final_spec=current_spec,
        rounds=round_idx,
        initial_score=initial_score,
        final_score=current_report.score,
        passed=current_report.passed,
        repairs_applied=repairs_applied,
        unresolved_flags=unresolved_final,
        ledger_entries=ledger_entries,
    )
