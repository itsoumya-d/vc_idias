# vc_idias

Venture Specification & Validation Engine with an autonomous **Verify-and-Repair Quality Loop**.

`vc_idias` validates startup specification outputs against a strict, quantitative rubric. Mechanical defects (schema issues, missing keys, formatting inconsistencies) are automatically resolved and recorded to a durable JSONL ledger across up to 3 repair rounds. Non-mechanical subjective faults (such as missing market research or TAM logic) are escalated directly for human review rather than hallucinated or guessed.

---

## Evaluation Rubric

The evaluation framework scores specifications from 0 to 100 based on `rubric.json`:

| Check ID | Check Name | Weight | Type | Description |
|---|---|:---:|:---:|---|
| `title_format` | Title Formatting | 20 | Mechanical | Stripped whitespace, valid non-empty string, title case |
| `market_opportunity` | Market & TAM Analysis | 25 | Non-Mechanical | Substantive market research and TAM estimation |
| `tech_feasibility` | Solo Dev & AI Stack | 25 | Non-Mechanical | Full-stack architecture, database, and LLM APIs |
| `monetization_structure` | Monetization Plan | 15 | Mechanical | Structured pricing tiers or transaction fee model |
| `required_metadata` | Schema & Tags | 15 | Mechanical | Schema version, platform target, and categorization tags |

**Passing Threshold**: Minimum composite score of **80 / 100**.

---

## Before & After Repair Example

### 1. Raw Input Spec (Score: 50 / 100 — FAILED)

```json
{
  "title": "   Agentic Data Pipeline Engine \n",
  "market_opportunity": {
    "tam_estimate": "$2.5B",
    "analysis": "Enterprise data engineering pipelines require automated quality validation before production ingestion."
  },
  "tech_stack": {
    "frontend": "Next.js 14",
    "backend": "Python FastAPI",
    "llm_api": "Claude 3.5 Sonnet & GPT-4o"
  }
}
```

*Failed Checks*:
- `title_format` (untrimmed whitespace)
- `monetization_structure` (missing pricing structure)
- `required_metadata` (missing schema version, platform, tags)

### 2. After Autonomous Repair Loop (Score: 100 / 100 — PASSED)

```json
{
  "title": "Agentic Data Pipeline Engine",
  "market_opportunity": {
    "tam_estimate": "$2.5B",
    "analysis": "Enterprise data engineering pipelines require automated quality validation before production ingestion."
  },
  "tech_stack": {
    "frontend": "Next.js 14",
    "backend": "Python FastAPI",
    "llm_api": "Claude 3.5 Sonnet & GPT-4o"
  },
  "monetization": {
    "tiers": {
      "starter": {"price_usd": 29, "features": ["Core Automation", "API Access"]},
      "enterprise": {"price_usd": 199, "features": ["Dedicated Agent Engine", "SLA"]}
    }
  },
  "schema_version": "1.0.0",
  "platform": "web",
  "tags": ["ai-agent", "saas", "automation"]
}
```

*Ledger Audit Entry (`ledger.jsonl`)*:
```json
{
  "timestamp": "2026-11-30T07:40:00Z",
  "round": 1,
  "score_before": 50,
  "score_after": 100,
  "repairs_applied": ["title_format", "monetization_structure", "required_metadata"],
  "unresolved_flags": []
}
```

---

## Use it from an agent

Install the package and copy the skill into your agent's skills directory (Claude Code, Codex, or Cursor):

```bash
git clone https://github.com/itsoumya-d/vc_idias.git && cd vc_idias
pip install -e .
mkdir -p .claude/skills && cp -r skills/vc-idias .claude/skills/vc-idias
```

First prompt to give:

> Use the `vc-idias` skill to validate `tests/fixtures/broken_spec.json`, preview the mechanical repairs with `--dry-run`, ask for my approval before modifying any files, and apply the approved changes.

Measured with `python -m vc_idias verify tests/fixtures/broken_spec.json`:
- Before: failed (`No module named vc_idias`; required custom inline Python).
- After: `Score: 50/80 — FAILED` in `0.066s`, repaired to `100/100` with `repair --apply`.

---

## Benchmark

One command — no install needed, it adds `src/` itself:

```bash
python bench/run_bench.py
```

It generates 750 deterministic specs (250 per category), runs the full verify+repair path on each, writes `results/results.json`, and exits non-zero unless every expectation held. Measured on this laptop (Python 3.15.2):

| Category | Specs | Expected behaviour | Passed |
|---|---:|---|---:|
| Mechanically broken | 250 | Score 50 → repaired to 100 | 250/250 |
| Non-mechanical fault | 250 | Missing market reported, spec left alone at 75 | 250/250 |
| Already valid | 250 | Score 100, zero repair rounds | 250/250 |

Total: **750/750 in 0.047s = 15,957.66 ops/s, accuracy 100%**. Re-run the command to re-measure on your machine; the checked-in numbers are in `results/results.json`.

---

## Running Tests

```bash
pytest -v
```
