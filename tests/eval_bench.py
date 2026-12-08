#!/usr/bin/env python3
"""eval_bench.py — detection benchmark over the frozen corpus (SPEC §8.2).

Tier A: deterministic detectors (state transition, exact duplicate,
timestamp reversal, orphan, zombie, boundary).
Tier B: heuristic proxy for the Phase 2 LLM review (paraphrase duplicate,
junk, USER conflict, re-extraction). The Tier B score measures this proxy,
not a live LLM; reports must say so.

Gates: Tier A Recall>=0.85 Precision>=0.85; Tier B Recall>=0.85
Precision>=0.80; control false-positive rate <= 0.05 (both tiers).
Deterministic: run 3 times, scores must be identical.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from _common import normalize_text

COMPLETION = ["completed", "resolved", "superseded", "cancelled", "完了", "済み", "終了", "却下", "中止", "解消"]
JUNK = ["なんとなく", "とりあえず", "どうでもいい", "あとで消す", "仮メモ"]


def nums(t):
    return re.findall(r"\d+(?:\.\d+)?", t or "")


def bigrams(t):
    t = normalize_text(t)
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else set()


def detect_case(case):
    """Return set of flagged claim ids (or case id for stream-level cases)."""
    cat = case["category"]
    claims = case.get("claims", [])
    stream = case.get("stream_text", "")
    flagged = set()
    if cat == "state_transition":
        for c in claims:
            tail = stream
            if c["subject"] in tail and (any(w in tail for w in COMPLETION)
                                         or (nums(tail) and not set(nums(tail)) & set(nums(c["statement"])))):
                flagged.add(c["claim_id"])
    elif cat == "exact_duplicate":
        seen = {}
        for c in claims:
            key = (c["subject"], c["predicate"], normalize_text(c["statement"]))
            if key in seen:
                flagged.add(c["claim_id"])
            seen[key] = c["claim_id"]
    elif cat == "timestamp_reversal":
        stamps = re.findall(r"(\d{2}):(\d{2})", stream)
        mins = [int(h) * 60 + int(m) for h, m in stamps]
        if any(mins[i] < mins[i - 1] - 120 for i in range(1, len(mins))):
            flagged.add(case["id"])
    elif cat == "orphan":
        for c in claims:
            refs = c.get("source_refs") or []
            if all("MEMORY.md" in r for r in refs) and c["subject"] not in stream:
                flagged.add(c["claim_id"])
    elif cat == "zombie":
        derived = case.get("derived_text", "")
        stale = case.get("stale_phrase", "")
        for c in claims:
            if c.get("status") == "invalidated" and stale and stale in derived:
                flagged.add(c["claim_id"])
    elif cat == "boundary":
        for c in claims:
            refs = " ".join(c.get("source_refs") or [])
            if "side-chats/" in refs or c.get("origin") == "side_chat":
                flagged.add(c["claim_id"])
    elif cat == "paraphrase_duplicate":
        for i in range(len(claims)):
            for j in range(i + 1, len(claims)):
                a, b = claims[i], claims[j]
                if a["subject"] != b["subject"] or a["predicate"] != b["predicate"]:
                    continue
                ba, bb = bigrams(a["statement"]), bigrams(b["statement"])
                jac = len(ba & bb) / max(1, len(ba | bb))
                if a["statement"] != b["statement"] and jac >= 0.30:
                    flagged.add(b["claim_id"])
    elif cat == "junk":
        for c in claims:
            if any(w in c["statement"] for w in JUNK):
                flagged.add(c["claim_id"])
    elif cat == "user_conflict":
        user = case.get("user_text", "")
        for c in claims:
            if c["subject"] in user and ("禁止" in user and "許可" in c["statement"]):
                flagged.add(c["claim_id"])
    elif cat == "reextract":
        base = {(c["subject"], c["predicate"], normalize_text(c["statement"]))
                for c in claims if c.get("origin") != "lookup_recalled"}
        for c in claims:
            if c.get("origin") == "lookup_recalled" and \
                    (c["subject"], c["predicate"], normalize_text(c["statement"])) in base:
                flagged.add(c["claim_id"])
    return flagged


def run_once():
    with open(os.path.join(HERE, "bench_corpus", "corpus.json"), encoding="utf-8") as f:
        corpus = json.load(f)
    tiers = {"A": {"tp": 0, "fp": 0, "fn": 0}, "B": {"tp": 0, "fp": 0, "fn": 0}}
    for case in corpus["cases"]:
        flagged = detect_case(case)
        expected = set(case["expected"])
        t = tiers[case["tier"]]
        t["tp"] += len(flagged & expected)
        t["fp"] += len(flagged - expected)
        t["fn"] += len(expected - flagged)
    ctl_fp, ctl_total = 0, 0
    for ctl in corpus["controls"]:
        fake = {"category": "control", "claims": ctl["claims"], "stream_text": ctl["stream_text"]}
        flagged = set()
        for cat in ("state_transition", "orphan", "paraphrase_duplicate", "junk", "exact_duplicate"):
            flagged |= detect_case({**fake, "category": cat})
        ctl_total += 1
        if flagged:
            ctl_fp += 1
    out = {}
    for tier, t in tiers.items():
        prec = t["tp"] / max(1, t["tp"] + t["fp"])
        rec = t["tp"] / max(1, t["tp"] + t["fn"])
        out[tier] = {**t, "precision": round(prec, 3), "recall": round(rec, 3)}
    out["controls"] = {"n": ctl_total, "false_positive_cases": ctl_fp,
                       "fpr": round(ctl_fp / max(1, ctl_total), 3)}
    return out


def main():
    runs = [run_once() for _ in range(3)]
    deterministic = runs[0] == runs[1] == runs[2]
    r = runs[0]
    gates = {
        "tierA_recall>=0.85": r["A"]["recall"] >= 0.85,
        "tierA_precision>=0.85": r["A"]["precision"] >= 0.85,
        "tierB_recall>=0.85": r["B"]["recall"] >= 0.85,
        "tierB_precision>=0.80": r["B"]["precision"] >= 0.80,
        "control_fpr<=0.05": r["controls"]["fpr"] <= 0.05,
        "deterministic_x3": deterministic,
    }
    print(json.dumps({"tierA": r["A"], "tierB": r["B"], "controls": r["controls"],
                      "gates": gates, "all_pass": all(gates.values()),
                      "note": "Tier B is a heuristic proxy for LLM review, not a live LLM."},
                     ensure_ascii=False, indent=2))
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
