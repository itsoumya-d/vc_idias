"""
End-to-end tests for the vc-idias CLI wrapper and agent skill workflow.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "broken_spec.json"
SKILL_PATH = REPO_ROOT / "skills" / "vc-idias" / "SKILL.md"
README_PATH = REPO_ROOT / "README.md"


def _run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "vc_idias", *args],
        cwd=str(cwd or REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def test_skill_markdown_structure():
    assert SKILL_PATH.exists(), f"Missing skill file: {SKILL_PATH}"
    text = SKILL_PATH.read_text(encoding="utf-8")

    assert "When to Use" in text
    steps = re.findall(r"^\d+\.\s+", text, flags=re.MULTILINE)
    assert len(steps) >= 5, f"Expected at least 5 numbered steps, found {len(steps)}"

    for expected in (
        "python -m vc_idias rubric",
        "python -m vc_idias verify",
        "python -m vc_idias repair",
        "--dry-run",
        "--apply",
        "pytest -v",
    ):
        assert expected in text, f"Missing expected command/flag in SKILL.md: {expected}"

    lower = text.lower()
    assert "approval" in lower or "approve" in lower


def test_skill_commands_end_to_end(tmp_path: Path):
    spec_path = tmp_path / "spec.json"
    ledger_path = tmp_path / "ledger.jsonl"
    shutil.copyfile(FIXTURE_PATH, spec_path)
    original_bytes = spec_path.read_bytes()

    # Step 1: inspect rubric
    res_rubric = _run_cli("rubric")
    assert res_rubric.returncode == 0
    assert "threshold" in res_rubric.stdout.lower()
    assert "80" in res_rubric.stdout
    assert "title_format" in res_rubric.stdout

    # Step 2: initial verify fails with 50/100
    res_verify_before = _run_cli("verify", str(spec_path))
    assert res_verify_before.returncode == 1
    assert "50" in res_verify_before.stdout
    assert "FAILED" in res_verify_before.stdout

    # Step 3: dry-run previews repair without touching files
    res_dry = _run_cli("repair", str(spec_path), "--dry-run")
    assert res_dry.returncode == 0
    assert "50 -> 100" in res_dry.stdout
    assert "approval" in res_dry.stdout.lower()
    assert spec_path.read_bytes() == original_bytes
    assert not ledger_path.exists()

    # Step 5: apply approved repairs and write ledger
    res_apply = _run_cli(
        "repair",
        str(spec_path),
        "--apply",
        "--ledger",
        str(ledger_path),
    )
    assert res_apply.returncode == 0
    assert "100" in res_apply.stdout
    assert ledger_path.exists()

    repaired = json.loads(spec_path.read_text(encoding="utf-8"))
    assert repaired["title"] == "Agentic Data Pipeline Engine"
    assert repaired["schema_version"] == "1.0.0"
    assert "monetization" in repaired

    ledger_rows = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(ledger_rows) == 1
    assert ledger_rows[0]["score_before"] == 50
    assert ledger_rows[0]["score_after"] == 100

    # Step 6: re-verify passes with exit 0
    res_verify_after = _run_cli("verify", str(spec_path))
    assert res_verify_after.returncode == 0
    assert "100" in res_verify_after.stdout
    assert "PASSED" in res_verify_after.stdout


def test_cli_repair_defaults_to_dry_run_without_apply(tmp_path: Path):
    spec_path = tmp_path / "spec.json"
    shutil.copyfile(FIXTURE_PATH, spec_path)
    original_bytes = spec_path.read_bytes()

    res = _run_cli("repair", str(spec_path), cwd=tmp_path)
    assert res.returncode == 0
    assert spec_path.read_bytes() == original_bytes
    assert not (tmp_path / "ledger.jsonl").exists()


def test_cli_non_mechanical_failure_exits_nonzero(tmp_path: Path):
    spec_path = tmp_path / "missing_market.json"
    ledger_path = tmp_path / "ledger.jsonl"
    spec_path.write_text(
        json.dumps(
            {
                "title": "Deterministic Data Engine",
                "tech_stack": {
                    "frontend": "Vue 3",
                    "backend": "FastAPI",
                    "llm_api": "Claude 3.5 Sonnet",
                },
                "monetization": {"pricing": "Usage-based"},
                "schema_version": "1.0.0",
                "platform": "web",
                "tags": ["data"],
            }
        ),
        encoding="utf-8",
    )

    res = _run_cli("repair", str(spec_path), "--apply", "--ledger", str(ledger_path))
    assert res.returncode == 1
    assert "Market & TAM Analysis" in res.stdout
    saved = json.loads(spec_path.read_text(encoding="utf-8"))
    assert "market_opportunity" not in saved


def test_cli_missing_file_actionable_error(tmp_path: Path):
    missing = tmp_path / "does_not_exist.json"
    res = _run_cli("verify", str(missing))
    assert res.returncode == 2
    assert "not found" in res.stderr.lower()
    assert "next:" in res.stderr.lower()


def test_cli_invalid_json_actionable_error(tmp_path: Path):
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    res = _run_cli("verify", str(bad_file))
    assert res.returncode == 2
    assert "invalid json" in res.stderr.lower()
    assert "next:" in res.stderr.lower()


def test_readme_agent_section():
    text = README_PATH.read_text(encoding="utf-8")
    assert "Use it from an agent" in text
    assert "skills/vc-idias" in text
    assert "First prompt" in text or "first prompt" in text
