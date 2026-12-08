#!/usr/bin/env python3
"""test_regressions.py — regression tests for the 2026-12-08 tuning round.

Covers the false-positive patterns found in the first real surgery
(2026-12-07) and apply_patch.py's two-stage external-edit mode:
  1. Dates mentioned mid-sentence are not file_date_mismatch events.
  2. Runtime-inserted blocks (Demoted / Verified extraction, UTC clocks)
     do not produce timestamp_reversal; a genuine in-section reversal does.
  3. Multi-line MEMORY entries are matched at entry level (no per-line
     unregistered fragments).
  4. Orphan detection matches by key terms, not the raw subject string.
  5. State-update requires subject + completion in the same sentence,
     and plan/negation sentences are excluded.
  6. apply_patch --stage / --verify-external: byte-exact match commits
     (claims installed, append applied, state updated); a mismatch aborts
     with exit 2 and changes nothing.
Run: python3 tests/test_regressions.py  (exit 0 = all pass)
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import scan as scan_mod  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def test_stream_warnings(tmp):
    p = os.path.join(tmp, "memory", "2026-12-01.md")
    # Body mentions of other dates + an inserted Demoted block whose
    # heading carries a UTC clock, followed by earlier-looking JST times.
    write(p, """# 2026-12-01

- 会議は 2026-12-20 に予定されている。前回は 2026-11-10 だった。
- [2026-12-01 10:00] 作業を開始した
- [2026-12-01 11:30] 作業を終えた

## Demoted from MEMORY.md (04:39 UTC, run sirun_x)

- [2026-12-01 09:00] 降格された古い項目
- [2026-12-01 09:30] もう一つの古い項目
""")
    _ev, warnings = scan_mod.parse_stream_events([p])
    kinds = [w["kind"] for w in warnings]
    check("body-date mentions are not mismatches", "file_date_mismatch" not in kinds, str(warnings))
    check("inserted UTC block causes no reversal", "timestamp_reversal" not in kinds, str(warnings))

    p2 = os.path.join(tmp, "memory", "2026-12-02.md")
    write(p2, """# 2026-12-02

- [2026-12-02 15:00] 午後の作業
- [2026-12-02 09:00] なぜか朝に戻る記録
""")
    _ev2, w2 = scan_mod.parse_stream_events([p2])
    check("genuine in-section reversal is still flagged",
          any(w["kind"] == "timestamp_reversal" for w in w2), str(w2))

    p3 = os.path.join(tmp, "memory", "2026-12-03.md")
    write(p3, """# 2026-12-03

- [2026-11-20 10:00] 別日付の節スタンプ
""")
    _ev3, w3 = scan_mod.parse_stream_events([p3])
    check("structural stamp far from file date is still a mismatch",
          any(w["kind"] == "file_date_mismatch" for w in w3), str(w3))


def test_detect_tuning():
    claims = [
        {"claim_id": "c1", "subject": "Widget-9000", "subject_aliases": [],
         "predicate": "entry_statement", "statement": "Widget-9000 は出荷済みである",
         "status": "active", "valid_to": None, "source_refs": ["MEMORY.md#L3"],
         "access_timestamps": [], "recorded_at": "2026-12-01T00:00:00+09:00"},
        {"claim_id": "c2", "subject": "Memo from Alex on 2026-12-03",
         "subject_aliases": [], "predicate": "entry_statement",
         "statement": "レポート課題 (report assignment) due Friday 2026-12-11 by 5 o'clock",
         "status": "active", "valid_to": None, "source_refs": ["MEMORY.md#L5"],
         "access_timestamps": [], "recorded_at": "2026-12-01T00:00:00+09:00"},
        {"claim_id": "c3", "subject": "Phantom-XYZ", "subject_aliases": [],
         "predicate": "entry_statement", "statement": "Phantom-XYZ は存在しない製品である",
         "status": "active", "valid_to": None, "source_refs": ["MEMORY.md#L7"],
         "access_timestamps": [], "recorded_at": "2026-12-01T00:00:00+09:00"},
    ]
    memory_lines = [
        "## Facts", "",
        "- Widget-9000 は出荷済みである",
        "  （補足の継続行）",
        "",
        "- Memo from Alex on 2026-12-03: レポート課題 (report assignment) due Friday",
        "  2026-12-11 by 5 o'clock (17:00).",
        "",
        "- Phantom-XYZ は存在しない製品である",
    ]
    stream = ("今日はレポート課題の提出について話した。\n"
              "Widget-9000 の件は完了予定であり、まだ出荷されていない。\n"
              "別の行では完了という語だけが単独で出てくる。\n")
    out = scan_mod.detect(claims, [], "", memory_lines, stream)
    unreg_lines = {u["line_no"] for u in out["unregistered_active"]}
    check("multi-line entry is covered at entry level", 3 not in unreg_lines and 5 not in unreg_lines,
          str(out["unregistered_active"]))
    orphan_ids = {o["claim_id"] for o in out["orphan_claims"]}
    check("key-term match keeps memo claim out of orphans", "c2" not in orphan_ids, str(orphan_ids))
    check("truly absent subject is still an orphan", "c3" in orphan_ids, str(orphan_ids))
    su_ids = {s["claim_id"] for s in out["state_update_candidates"]}
    check("plan/negation sentence does not raise state-update", "c1" not in su_ids,
          str(out["state_update_candidates"]))

    stream2 = stream + "Widget-9000 の出荷が完了した。\n"
    out2 = scan_mod.detect(claims, [], "", memory_lines, stream2)
    su2 = {s["claim_id"] for s in out2["state_update_candidates"]}
    check("same-sentence completion raises state-update", "c1" in su2,
          str(out2["state_update_candidates"]))


def run_apply(root, *extra):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, "apply_patch.py"),
                           "--root", root, *extra],
                          capture_output=True, text=True)


def test_external_mode(tmp):
    root = os.path.join(tmp, "root")
    mem = os.path.join(root, "MEMORY.md")
    note = os.path.join(root, "memory", "2026-12-08.md")
    write(mem, "# MEMORY\n\n- old entry\n")
    write(note, "# note\n")
    new_content = "# MEMORY\n\n- new entry (edited externally)\n"
    new_file = os.path.join(tmp, "MEMORY.new.md")
    write(new_file, new_content)
    claims_file = os.path.join(tmp, "claims.jsonl")
    write(claims_file, json.dumps({"claim_id": "x1", "statement": "s"}) + "\n")
    expected = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in (mem, note)}
    exp_path = os.path.join(tmp, "expected.json")
    write(exp_path, json.dumps(expected))
    manifest = {"files": {mem: new_file},
                "appends": {note: "- appended at commit\n"},
                "claims_file": claims_file,
                "summary": "external mode regression test"}
    man_path = os.path.join(tmp, "manifest.json")
    write(man_path, json.dumps(manifest))

    r = run_apply(root, "--expected-hashes", exp_path, "--patch-manifest", man_path, "--stage")
    out = json.loads(r.stdout)
    check("stage succeeds", r.returncode == 0 and out["status"] == "staged", r.stdout + r.stderr)
    stage_dir = out["stage_dir"]
    check("stage does not touch target", open(mem, encoding="utf-8").read() == "# MEMORY\n\n- old entry\n")

    # Commit attempt BEFORE the external edit: must abort and change nothing.
    r = run_apply(root, "--verify-external", "--stage-dir", stage_dir)
    check("verify before edit aborts with exit 2", r.returncode == 2 and
          json.loads(r.stdout)["status"] == "aborted_external_mismatch", r.stdout + r.stderr)
    rt = os.path.join(root, "workspace", "muse-surgeon")
    check("aborted commit installs no claims", not os.path.exists(os.path.join(rt, "claims.jsonl")))
    check("aborted commit leaves note untouched",
          open(note, encoding="utf-8").read() == "# note\n")

    # Simulate the agent's file-edit, then commit.
    write(mem, new_content)
    r = run_apply(root, "--verify-external", "--stage-dir", stage_dir)
    out = json.loads(r.stdout)
    check("verify after edit commits", r.returncode == 0 and out["status"] == "committed_external",
          r.stdout + r.stderr)
    check("claims installed at commit", os.path.exists(os.path.join(rt, "claims.jsonl")))
    check("append applied at commit", "appended at commit" in open(note, encoding="utf-8").read())
    state = json.load(open(os.path.join(rt, "state.json")))
    check("state updated at commit", state["last_surgery_at"] is not None and
          state["history"][-1].get("mode") == "external_edit_verified")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        test_stream_warnings(tmp)
        test_detect_tuning()
        test_external_mode(tmp)
    print(json.dumps({"all_pass": not FAILURES, "failures": FAILURES}))
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    raise SystemExit(main())
