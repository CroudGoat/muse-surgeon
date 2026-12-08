#!/usr/bin/env python3
"""mcnemar.py — exact McNemar test over the paired rows of any
MuseMemoryEval report (tier1/tier2/tier3 JSON). Rows for the two
systems are index-aligned by construction in every runner.
Usage: python3 mcnemar.py <report.json> [<report.json> ...]
"""
import json
import math
import sys


def mcnemar(base_rows, surg_rows, label=""):
    assert len(base_rows) == len(surg_rows), label
    b = sum(1 for x, y in zip(base_rows, surg_rows) if x["correct"] and not y["correct"])
    c = sum(1 for x, y in zip(base_rows, surg_rows) if y["correct"] and not x["correct"])
    n = b + c
    if n == 0:
        p = 1.0
    else:
        tail = sum(math.comb(n, k) for k in range(0, min(b, c) + 1)) * (0.5 ** n)
        p = min(1.0, 2 * tail)
    acc_b = sum(r["correct"] for r in base_rows) / len(base_rows)
    acc_s = sum(r["correct"] for r in surg_rows) / len(surg_rows)
    return {"label": label, "n": len(base_rows),
            "baseline_acc": round(acc_b, 3), "surgeon_acc": round(acc_s, 3),
            "b_baseline_only": b, "c_surgeon_only": c,
            "n_discordant": n, "p_exact": round(p, 4)}


def main():
    for path in sys.argv[1:]:
        r = json.load(open(path))
        rows = r["rows"] if "rows" in r else {
            "baseline": r["baseline"]["rows"], "surgeon": r["surgeon"]["rows"]}
        print(json.dumps(mcnemar(rows["baseline"], rows["surgeon"], path),
                         ensure_ascii=False))
        # subset: main-set rows only for tier3-style reports
        for pred_excl, label in (("hard", "main-only"), ("adversarial", "main-only")):
            mb = [x for x in rows["baseline"] if x["predicate"] != pred_excl]
            ms = [x for x in rows["surgeon"] if x["predicate"] != pred_excl]
            if 0 < len(mb) < len(rows["baseline"]):
                print(json.dumps(mcnemar(mb, ms, path + " " + label),
                                 ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
