"""
Tests for verify-and-repair quality loop in vc_idias.
"""

import json
from pathlib import Path
from vc_idias.repair import verify, repair


RUBRIC_PATH = Path(__file__).resolve().parent.parent / "rubric.json"


def test_verify_perfect_spec(tmp_path):
    rubric_file = RUBRIC_PATH
    spec = {
        "title": "Agentic Compliance Sentinel",
        "market_opportunity": {
            "tam_estimate": "$4.5B",
            "analysis": "Regulatory reporting in financial services demands automated validation to meet continuous compliance mandates."
        },
        "tech_stack": {
            "frontend": "Next.js 14",
            "backend": "FastAPI Python 3.11",
            "llm_api": "Claude 3.5 Sonnet & OpenAI GPT-4o"
        },
        "monetization": {
            "tiers": {"pro": 99, "enterprise": 499}
        },
        "schema_version": "1.0.0",
        "platform": "web",
        "tags": ["fintech", "ai-agents", "compliance"]
    }

    report = verify(spec, rubric=rubric_file)
    assert report.score == 100
    assert report.passed is True
    assert len(report.failed_checks) == 0


def test_broken_fixture_repaired_and_passes(tmp_path):
    rubric_file = RUBRIC_PATH
    ledger_file = tmp_path / "test_ledger.jsonl"

    # Broken fixture: substantive market & tech are present (50 points),
    # but mechanical fields (title formatting, monetization, metadata) are missing/broken.
    # Initial score: 50/100 (below threshold 80).
    broken_spec = {
        "title": "   Unformatted Venture Name   \n",
        "market_opportunity": {
            "tam_estimate": "$2.1B",
            "analysis": "SaaS workflow orchestration across disparate cloud environments needs autonomous agents."
        },
        "tech_stack": {
            "frontend": "React Native",
            "backend": "Node.js 20 Express",
            "llm_api": "Gemini 1.5 Pro"
        }
        # missing monetization_structure and required_metadata
    }

    initial_report = verify(broken_spec, rubric=rubric_file)
    assert initial_report.score < 80
    assert initial_report.passed is False
    assert len(initial_report.mechanical_failures) == 3

    result = repair(broken_spec, rubric=rubric_file, ledger_path=ledger_file, max_rounds=3)
    assert result.passed is True
    assert result.final_score >= 80
    assert result.final_spec["title"] == "Unformatted Venture Name"
    assert "monetization" in result.final_spec
    assert result.final_spec["schema_version"] == "1.0.0"
    assert result.final_spec["platform"] in ("mobile", "web", "cross-platform")

    # Verify ledger was written
    assert ledger_file.exists()
    lines = [json.loads(line) for line in ledger_file.read_text().splitlines() if line.strip()]
    assert len(lines) >= 1
    assert lines[0]["score_before"] < lines[0]["score_after"]


def test_non_mechanical_fault_reported_not_guessed(tmp_path):
    rubric_file = RUBRIC_PATH
    ledger_file = tmp_path / "test_ledger_non_mech.jsonl"

    # Subjective/non-mechanical fault: missing market opportunity analysis.
    spec_with_non_mech_fault = {
        "title": "Deterministic Data Engine",
        # market_opportunity is missing entirely (non-mechanical)
        "tech_stack": {
            "frontend": "Vue 3",
            "backend": "FastAPI",
            "llm_api": "Anthropic Claude"
        },
        "monetization": {
            "pricing": "Usage-based tiering"
        },
        "schema_version": "1.0.0",
        "platform": "cross-platform",
        "tags": ["data", "orchestration"]
    }

    report = verify(spec_with_non_mech_fault, rubric=rubric_file)
    assert report.score == 75  # 100 - 25
    assert report.passed is False
    assert len(report.non_mechanical_failures) == 1
    assert report.non_mechanical_failures[0].check_id == "market_opportunity"
    assert len(report.mechanical_failures) == 0

    # Repair should NOT fabricate market research
    result = repair(spec_with_non_mech_fault, rubric=rubric_file, ledger_path=ledger_file, max_rounds=3)
    assert result.passed is False
    assert result.final_score == 75
    assert "market_opportunity" not in result.final_spec
    assert len(result.unresolved_flags) >= 1
    assert "Market & TAM Analysis" in result.unresolved_flags[0]


def test_ledger_audit_trail(tmp_path):
    rubric_file = RUBRIC_PATH
    ledger_file = tmp_path / "ledger_audit.jsonl"

    broken_spec = {
        "title": "  Untrimmed Title  ",
        "market_opportunity": {
            "tam_estimate": "$10B",
            "analysis": "Enterprise autonomous agents for enterprise resource planning integration."
        },
        "tech_stack": {
            "frontend": "Next.js",
            "backend": "Python FastAPI",
            "llm_api": "OpenAI GPT-4o"
        }
    }

    result = repair(broken_spec, rubric=rubric_file, ledger_path=ledger_file, max_rounds=3)
    assert result.rounds >= 1
    assert len(result.ledger_entries) >= 1
    entry = result.ledger_entries[0]
    assert "timestamp" in entry
    assert "round" in entry
    assert "score_before" in entry
    assert "score_after" in entry
    assert "repairs_applied" in entry
