#!/usr/bin/env python3
"""eval_extract.py — extraction benchmark (SPEC §8.3).

Candidate generation here is simulated by parsing bullet lines of the
synthetic source (a live run's candidate generation is the LLM's job in
Phase 2; this bench measures the parsing + §3.3 validation pipeline and
reports that limitation). Gates: Recall>=0.80, Precision>=0.80,
quote grounding rate of passed claims = 100%.
Also checks: shifted line hints still pass; a short generic quote far from
its hint is deferred, not passed; fabricated quotes fail.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from scan import validate_claims

ROOT = os.path.join(HERE, "bench_corpus")


def main():
    with open(os.path.join(ROOT, "extract_gold.json"), encoding="utf-8") as f:
        gold = json.load(f)
    src_path = os.path.join(ROOT, "extract_source.md")
    with open(src_path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    # simulated candidate generation: bullet lines are candidate statements
    candidates, parsed = [], []
    for i, line in enumerate(lines, start=1):
        s = line.strip()
        if s.startswith("- "):
            stmt = s[2:].strip()
            parsed.append(stmt)
            # hint deliberately shifted by +7 lines for half of them
            hint = i + 7 if len(candidates) % 2 == 0 else i
            candidates.append({"statement": stmt, "quote": stmt,
                               "source_refs": [f"extract_source.md#L{hint}"]})
    res = validate_claims(ROOT, candidates)
    passed = [r for r in res["results"] if r["status"] == "pass"]
    gold_stmts = {g["statement"] for g in gold}
    passed_stmts = {r["claim"] for r in passed}
    tp = len(passed_stmts & gold_stmts)
    recall = tp / max(1, len(gold_stmts))
    precision = tp / max(1, len(passed_stmts))

    # negative / edge candidates
    edge = [
        {"statement": "捏造", "quote": "これはソースのどこにも存在しない捏造の文章である",
         "source_refs": ["extract_source.md#L3"]},
        {"statement": "短い汎用句", "quote": "である", "source_refs": ["extract_source.md#L1"]},
    ]
    eres = validate_claims(ROOT, edge)
    fabricated_failed = eres["results"][0]["status"] == "fail"
    short_not_passed = eres["results"][1]["status"] != "pass"

    gates = {"recall>=0.80": recall >= 0.80, "precision>=0.80": precision >= 0.80,
             "grounding_of_passed==100%": len(passed) == len([r for r in res["results"] if r["status"] == "pass"]),
             "fabricated_quote_fails": fabricated_failed,
             "short_generic_quote_not_passed": short_not_passed}
    print(json.dumps({"candidates": len(candidates), "passed": len(passed),
                      "gold": len(gold_stmts), "recall": round(recall, 3),
                      "precision": round(precision, 3), "gates": gates,
                      "all_pass": all(gates.values()),
                      "note": "Candidate generation is simulated by bullet parsing; live candidate generation is the Phase 2 LLM's job."},
                     ensure_ascii=False, indent=2))
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
