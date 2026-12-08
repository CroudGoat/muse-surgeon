---
name: muse-surgeon
description: Diagnose and repair Muse memory integrity — stale facts, contradictions, duplicates, zombie derived text — at claim level with ACT-R activation, bitemporal invalidation, approval gate, TOCTOU hash check and read-back verification. Use when the user asks for a memory checkup, memory cleanup, memory surgery, or on the periodic due check.
---

# muse-surgeon

Memory surgery for Muse workspaces. This package is self-contained:
the operative rules live in `references/` next to this file.
The unit of work is a Claim (structured statement + bitemporal validity + provenance),
kept in the side ledger `~/workspace/muse-surgeon/claims.jsonl`.
`MEMORY.md` itself always stays plain, human-readable Markdown — never write claim IDs,
skill tags or machine markers into it.

## Hard rules

- Never change any file before the user's explicit approval in Phase 3.
- Never Drop a claim. Removal from `MEMORY.md` is always demotion to `dormant`
  in the ledger, or invalidation (`valid_to` closed). There is no physical deletion.
- Never register a claim that did not pass quote validation (§ extraction).
- Text marked `[RECALLED_FROM_HISTORY: DO_NOT_REEXTRACT]` must never be written
  back into the Memory Stream or `MEMORY.md` as a new fact. Log the recall in
  `access_log.jsonl` only. Note: this guard covers this skill's own sessions;
  the runtime background jobs do not read this file.
- Orphan claims (in `MEMORY.md` but never in the Stream) are never auto-demoted.
- `HEARTBEAT.md` is out of scope. Layer 1 and Layer 4 files are audit-only.
- Report the limits every time in Phase 3: activation is a proxy based on
  observable mentions (normal conversation recall is not observable), and the
  re-extraction guard does not bind the runtime background jobs.

## Layers

- Layer 1 (audit-only): `SOUL.md`, `IDENTITY.md`, `AGENTS.md`,
  `PROACTIVE_PREFERENCES.md`, `USER.md`, custom skills.
- Layer 2 (append-only): `~/memory/YYYY-MM-DD.md` — the Memory Stream.
  Only append natural-language correction / completion logs at the end.
- Layer 3 (surgery target): `MEMORY.md`.
- Layer 4 (audit-only): `~/dreams/` derived output, `~/memory/people/`,
  `~/memory/groups/`, `~/memory/bank/`, goals / tracking files.
  Zombie text here is fixed only via a Layer 2 correction log plus a
  `pending_derived_checks` entry with a deadline (3 regenerations or 72h).

Details: `references/layer-policy.md`.

## Workflow (6 phases)

Scripts live in `scripts/` next to this file. Run them, never read their source
into context; consume only their JSON output. All scripts are Python stdlib only.
`--root <dir>` overrides the home root (used for dummy-environment tests);
default root is the user's home.

### Phase 1 — Scan
```
python3 scripts/check_due.py
python3 scripts/scan.py            # add --full for all Stream files
```
Keep the returned fingerprints (SHA-256 per file). If `pending_derived_checks`
exist, also run `python3 scripts/scan.py --verify-derived`.

### Phase 2 — Diagnosis
Read `references/` as needed. Use the deterministic detectors from scan.py
(unregistered_active, conflict_candidates, state_update_candidates, warnings)
and add semantic review: paraphrase duplicates, junk, USER.md conflicts,
ACT-R ranking (formula and thresholds in `references/forgetting-policy.md`).
Use `python3 scripts/scan.py --lookup "<keyword>"` only to check history
outside the scan window; its output carries the DO_NOT_REEXTRACT marker.

New claims are extracted per `references/extraction-rules.md`:
LLM proposes candidates, `scan.py --validate-claims <file>` verifies quote
grounding (file-wide, markdown/whitespace normalised, line numbers are hints,
resolved line is recorded), entity resolution via aliases, and nothing is
registered without Phase 3 approval.

### Phase 3 — Pre-op conference (approval gate)
Present a numbered proposal, changing nothing:
1. Invalidation / state transitions
2. Duplicate merges
3. ACT-R dormant demotions
4. Needs confirmation: true contradictions, orphans, Layer 1 promotions,
   new claim registrations, entity identifications, low-confidence claims (< 0.6)
5. Layer 4 correction-log drafts
Include estimated token savings and the two standing limits (activation proxy,
re-extraction guard scope). Wait for the user's approval.

### Phase 4 — Surgery
Write the approved new contents to temp files, build a patch manifest, then:
```
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json> --dry-run
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json>
```
On hash mismatch the script stops with non-zero exit and changes nothing;
report it and restart from Phase 1.

MEMORY.md is runtime-guarded: scripts cannot overwrite or rename it
(EPERM). For MEMORY.md targets use the two-stage external-edit mode:
```
python3 scripts/apply_patch.py --expected-hashes <hashes.json> --patch-manifest <manifest.json> --stage
# apply the staged change with the file-editing tool, then:
python3 scripts/apply_patch.py --verify-external --stage-dir <stage_dir>
```
--stage only checks hashes, backs up, and stages the expected contents.
--verify-external commits (claims install, appends, state update) only if
the target now matches the staged SHA-256 byte for byte; on mismatch it
aborts with exit 2 and changes nothing.

### Phase 5 — Post-op verification
apply_patch.py already performs read-back verification (100% required).
Re-run `python3 scripts/scan.py` and confirm no new contradictions or format
damage. If a Layer 4 correction was logged, confirm the
`pending_derived_checks` entry (with deadline) is registered; never report a
derived fix as resolved until `--verify-derived` confirms it after a
regeneration cycle.

### Phase 6 — Record
Append a one-line natural-language surgery log to today's Stream file end.
Record failures (wrong invalidation, verification failure) the same way, as
lessons for the next surgery.

## Uninstall (抜糸)
Before deleting this skill or its runtime directory, the export is mandatory:
```
python3 scripts/scan.py --export-markdown ~/workspace/muse-surgeon-export-YYYYMMDD.md
```
Verify the exported claim count matches `claims.jsonl`; only then delete.
See `references/layer-policy.md`.

## Benchmarks
Detection, extraction and QA quality are gated by `tests/eval_bench.py`,
`tests/eval_extract.py` and `tests/eval_qa.py` against the frozen corpus in
`tests/bench_corpus/`. Never report the skill as working while a gate fails.
`tests/test_regressions.py` covers the scan tuning and the two-stage
external-edit mode. `tests/memory_eval/` holds MuseMemoryEval, the
comparison benchmark against the plain flat-memory design (closed
2026-12-08; see its SPEC.md).
