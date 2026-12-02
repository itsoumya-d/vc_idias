---
name: vc-idias
description: Validate and deterministically repair startup specification JSON files against rubric.json with human-approved writes and JSONL audit logging.
---

# vc-idias Skill

## When to Use

Use this skill whenever you need to score a startup venture specification JSON file against `rubric.json`, identify mechanical schema/formatting defects versus non-mechanical content gaps (`market_opportunity`, `tech_feasibility`), preview deterministic repairs safely in memory, obtain explicit user approval before modifying files, and record an audit trail in `ledger.jsonl`.

## Steps

1. Inspect the active evaluation rubric and passing threshold (`80/100`).
   Command:
   ```bash
   python -m vc_idias rubric
   ```
   Good result: Exits `0` and lists all five checks (`title_format`, `market_opportunity`, `tech_feasibility`, `monetization_structure`, `required_metadata`), their weights, and whether each check is mechanical or non-mechanical.

2. Score the target specification read-only before changing anything.
   Command:
   ```bash
   python -m vc_idias verify tests/fixtures/broken_spec.json
   ```
   Good result: Prints `Score: <N>/80 — PASSED|FAILED` and per-check `[PASS]`/`[FAIL]` reasons. Exits `0` if passing (`>= 80`), `1` if failing (`< 80`), or `2` with a `Next:` instruction on missing or invalid JSON.

3. Preview deterministic mechanical repairs without modifying any files or creating a ledger.
   Command:
   ```bash
   python -m vc_idias repair tests/fixtures/broken_spec.json --dry-run
   ```
   Good result: Exits `0`, prints `Score: <before> -> <after>`, `repairs_applied`, any unresolved non-mechanical flags, and a unified diff, ending with `Dry-run only: no files modified.`

4. Stop for human approval before modifying any file on disk.
   Command:
   ```bash
   # No command runs in this step — present the dry-run diff and unresolved flags to the user and wait for explicit confirmation.
   ```
   Good result: The user reviews the proposed mechanical diff (and any non-mechanical flags requiring human input) and explicitly approves writing the changes.

5. Apply the approved mechanical repairs and append the audit entry to `ledger.jsonl`.
   Command:
   ```bash
   python -m vc_idias repair tests/fixtures/broken_spec.json --apply --ledger ledger.jsonl
   ```
   Good result: Writes the updated JSON to the target file, appends one JSONL record (`timestamp`, `round`, `score_before`, `score_after`, `repairs_applied`, `unresolved_flags`) to `ledger.jsonl`, and exits `0` if passing (or `1` if non-mechanical faults remain).

6. Re-verify the updated specification and run the full test suite.
   Command:
   ```bash
   python -m vc_idias verify tests/fixtures/broken_spec.json && pytest -v
   ```
   Good result: `verify` prints `PASSED` (exit `0`) and `pytest -v` passes all tests without skipping or weakening any check.
