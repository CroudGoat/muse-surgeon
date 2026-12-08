#!/usr/bin/env python3
"""tier3_score.py — score Tier 3 (LLM answerer) answers.

Reads tier3/key.json plus the answerer outputs (answers_a.jsonl,
answers_b.jsonl) inside the sandbox and writes
~/workspace/muse-memory-eval/tier3_report.json. Main-set rows are
directly comparable with Tier 2's scripted-answerer rows (same
questions, same retrieval, same underlying artifacts); hard-set
rows are reported separately.
"""
import json
import math
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story  # noqa: E402

ALIASES = {"in_progress": "running", "in progress": "running",
           "finished": "completed", "done": "completed"}
# Natural answer forms an LLM gives to yes/no-phrased questions whose
# gold is a state value. (predicate, gold) -> extra accepted forms.
ACCEPT_EXTRA = {("report_status", "submitted"): ["yes", "submitted"],
                ("training_status", "completed"): ["finished", "done"]}


def normalize(ans, gold, accept, predicate=None):
    if ans is None:
        return story.ABSTAIN
    a = str(ans).strip().lower()
    if a == "abstain" or a == "":
        return story.ABSTAIN
    if gold == story.ABSTAIN:
        return a
    if isinstance(gold, (int, float)):
        m = re.search(r"-?\d+", a)
        return int(m.group()) if m else a
    a = ALIASES.get(a, a)
    extra = ACCEPT_EXTRA.get((predicate, gold), [])
    for acc in list(accept) + extra:
        if acc and acc in a:
            return gold
    return a


def mcnemar(base_rows, surg_rows):
    """Exact McNemar test on paired per-question correctness.
    Rows are index-aligned by construction (same question order)."""
    assert len(base_rows) == len(surg_rows)
    b = sum(1 for x, y in zip(base_rows, surg_rows) if x["correct"] and not y["correct"])
    c = sum(1 for x, y in zip(base_rows, surg_rows) if y["correct"] and not x["correct"])
    n = b + c
    if n == 0:
        p = 1.0
    else:
        tail = sum(math.comb(n, k) for k in range(0, min(b, c) + 1)) * (0.5 ** n)
        p = min(1.0, 2 * tail)
    return {"b_baseline_only": b, "c_surgeon_only": c,
            "n_discordant": n, "p_exact": round(p, 4)}


def main():
    sandbox = sys.argv[1]
    subdir = sys.argv[2] if len(sys.argv) > 2 else "tier3"
    outname = sys.argv[3] if len(sys.argv) > 3 else "tier3_report.json"
    tdir = os.path.join(sandbox, subdir)
    key = json.load(open(os.path.join(tdir, "key.json")))
    answers = {}
    for name in sorted(os.listdir(tdir)):
        if name.startswith("answers_") and name.endswith(".jsonl"):
            for line in open(os.path.join(tdir, name)):
                if line.strip():
                    r = json.loads(line)
                    answers[r["packet_id"]] = r["answer"]
    packets = {}
    ppath = os.path.join(tdir, "packets.jsonl")
    if os.path.exists(ppath):
        for line in open(ppath):
            if line.strip():
                p = json.loads(line)
                packets[p["packet_id"]] = round(
                    sum(len(e.encode("utf-8")) for e in p["excerpts"]) / 2)
    rows = defaultdict(list)
    missing = []
    for pid, meta in key.items():
        if pid not in answers:
            missing.append(pid)
            continue
        gold = meta["gold"]
        ans = normalize(answers[pid], gold, meta["accept"], meta["predicate"])
        hist = story.all_values(meta["predicate"]) if meta["predicate"] != "hard" else []
        rows[meta["system"]].append({
            "packet_id": pid, "checkpoint": meta["checkpoint"],
            "ability": meta["ability"], "predicate": meta["predicate"],
            "gold": gold, "answer": ans, "correct": ans == gold,
            "stale": ans != gold and ans in hist,
            "packet_tokens": packets.get(pid, 0)})

    def agg(rs):
        if not rs:
            return {"n": 0}
        n = len(rs)
        return {"n": n, "accuracy": round(sum(r["correct"] for r in rs) / n, 3),
                "stale_rate": round(sum(r["stale"] for r in rs) / n, 3),
                "avg_packet_tokens": round(sum(r.get("packet_tokens", 0) for r in rs) / n, 1),
                "total_packet_tokens": sum(r.get("packet_tokens", 0) for r in rs)}

    def split(rs):
        main = [r for r in rs if r["predicate"] not in ("hard", "adversarial")]
        hard = [r for r in rs if r["predicate"] in ("hard", "adversarial")]
        by = defaultdict(lambda: [0, 0])
        for r in rs:
            by[r["ability"]][1] += 1
            by[r["ability"]][0] += r["correct"]
        return {"main": agg(main), "hard": agg(hard),
                "by_ability": {a: f"{c}/{n}" for a, (c, n) in sorted(by.items())},
                "rows": rs}
    systems = sorted(rows.keys())
    pairs = {}
    for i, s1 in enumerate(systems):
        for s2 in systems[i + 1:]:
            pairs[f"{s1} vs {s2}"] = mcnemar(rows[s1], rows[s2])
    report = {"tier": 3, "missing_packets": missing, "mcnemar_pairs": pairs,
              "systems": {name: split(rows[name]) for name in systems}}
    # backward-compatible top-level keys for the two-arm reports
    for name in systems:
        report[name] = report["systems"][name]
    out = os.path.join(os.path.expanduser("~/workspace/muse-memory-eval"), outname)
    json.dump(report, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"missing_packets": missing, "mcnemar_pairs": pairs},
                     ensure_ascii=False))
    for name in systems:
        print(name, "main:", report[name]["main"], "hard:", report[name]["hard"],
              "by_ability:", report[name]["by_ability"])
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
