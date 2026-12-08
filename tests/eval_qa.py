#!/usr/bin/env python3
"""eval_qa.py — LongMemEval-style mini QA bench (SPEC §8.4).

25 questions over a synthetic ledger, 5 abilities x 5. Answers are computed
from the ledger respecting bitemporal validity. Gate: after surgery (post
ledger) no ability scores lower than before (pre ledger, where superseded
claims were left active).
"""
import json
import os
import sys
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
JST = timezone(timedelta(hours=9))


def parse(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z") if s else None


def valid_at(claim, at):
    vf = parse(claim.get("valid_from"))
    vt = parse(claim.get("valid_to"))
    if vf and at < vf:
        return False
    if vt and at >= vt:
        return False
    return True


def answer(claims, q, strategy="latest"):
    """strategy 'latest': bitemporal-aware retrieval (post-surgery).
    strategy 'first': flat first-match retrieval (pre-surgery baseline —
    a flat MEMORY.md read that hits the stale claim first)."""
    now = datetime(2026, 12, 7, tzinfo=JST)
    if q["ability"] == "abstention":
        hit = [c for c in claims if c["subject"] == q["subject"]]
        return None if not hit else hit[0]["value"]
    if q["ability"] == "multi_session":
        total = 0
        for s in q["subjects"]:
            vals = [c for c in claims if c["subject"] == s and valid_at(c, now)]
            if not vals:
                return None
            if strategy == "latest":
                vals.sort(key=lambda c: parse(c["valid_from"]))
                total += vals[-1]["value"]
            else:
                total += vals[0]["value"]
        return total
    at = now
    if q["ability"] == "temporal":
        at = datetime.strptime(q["at"], "%Y-%m-%d").replace(tzinfo=JST)
    vals = [c for c in claims if c["subject"] == q["subject"] and valid_at(c, at)]
    if not vals:
        return None
    if strategy == "latest":
        vals.sort(key=lambda c: parse(c["valid_from"]))
        return vals[-1]["value"]
    return vals[0]["value"]


def score(claims, questions, strategy="latest"):
    per = {}
    for q in questions:
        ok = answer(claims, q, strategy) == q["expect"]
        per.setdefault(q["ability"], []).append(ok)
    return {k: round(sum(v) / len(v), 3) for k, v in per.items()}


def main():
    with open(os.path.join(HERE, "bench_corpus", "qa_ledger.json"), encoding="utf-8") as f:
        data = json.load(f)
    pre = score(data["pre"], data["questions"], strategy="first")
    post = score(data["post"], data["questions"], strategy="latest")
    gates = {f"post>={k}": post[k] >= pre[k] for k in pre}
    gates["post_all_abilities>=0.99"] = all(v >= 0.99 for v in post.values())
    print(json.dumps({"pre": pre, "post": post, "gates": gates,
                      "all_pass": all(gates.values())}, ensure_ascii=False, indent=2))
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
