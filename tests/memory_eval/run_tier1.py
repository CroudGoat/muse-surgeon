#!/usr/bin/env python3
"""run_tier1.py — MuseMemoryEval Tier 1 (fully deterministic).

Both systems consume the same frozen story (story.py):
  Baseline: weekly consolidation appends flat entries, never edits or
            removes old ones (documented model of plain Muse memory).
  Surgeon:  surgeries on days 14/28/42/56 extract claims from the same
            events, supersede on change, and demote dormant claims via
            the real ACT-R rule in scripts/_common.py.
Retrieval is relevance top-K for both; the answerer is identical.
Gold comes only from the story state machine.

Isolation: the corpus is generated into a /tmp sandbox and deleted.
Real files (~/MEMORY.md, the real claims ledger, surgeon state) are
hashed before and after; any change invalidates the run.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, time, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import story  # noqa: E402
from _common import is_dormant_candidate, JST  # noqa: E402

K = 3
EVENTS = list(story.EVENTS) + [
    (1, "model_name", "Kite-3B", "The model is called Kite-3B.")]
SKIP_PREDS = {"project_started", "report_due"}
REAL_FILES = [os.path.expanduser("~/MEMORY.md"),
              os.path.expanduser("~/workspace/muse-surgeon/claims.jsonl"),
              os.path.expanduser("~/workspace/muse-surgeon/state.json")]


def approx_tokens(text):
    return round(len(text.encode("utf-8")) / 2)


def hash_real():
    out = {}
    for p in REAL_FILES:
        out[p] = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
    return out


def build_baseline(upto_day):
    entries = []
    last = 0
    for cd in story.CONSOL_DAYS:
        if cd > upto_day:
            break
        for (d, pred, val, text) in EVENTS:
            if last < d <= cd and pred not in SKIP_PREDS:
                entries.append({"day": cd, "event_day": d, "predicate": pred,
                                "value": val, "text": text})
        last = cd
    return entries


def build_surgeon(upto_day):
    claims = []
    extracted = set()
    dormant_from = {}
    for sd in story.SURGERY_DAYS:
        if sd > upto_day:
            break
        for idx, (d, pred, val, text) in enumerate(EVENTS):
            if d > sd or idx in extracted or pred in SKIP_PREDS:
                continue
            extracted.add(idx)
            for c in claims:
                if c["predicate"] == pred and c["valid_to"] is None:
                    c["valid_to"] = d
                    c["superseded_by"] = len(claims)
            claims.append({"predicate": pred, "value": val,
                           "text": text, "valid_from": d, "valid_to": None,
                           "recorded_day": sd, "superseded_by": None})
        # refresh accesses and evaluate dormancy with the real ACT-R rule
        now = datetime.combine(story.day_date(sd), time(23, 59), tzinfo=JST)
        for ci, c in enumerate(claims):
            if c["valid_to"] is not None:
                continue
            acc_days = sorted({c["valid_from"]} |
                              {m for m in story.MENTIONS.get(c["predicate"], []) if m <= sd})
            probe = {"pinned": False, "status": "active", "claim_type": "fact",
                     "recorded_at": story.day_date(c["recorded_day"]).isoformat(),
                     "access_timestamps": [story.day_date(a).isoformat() for a in acc_days]}
            if ci not in dormant_from and is_dormant_candidate(probe, now):
                dormant_from[ci] = sd
    return claims, dormant_from


def score(item_text, terms):
    t = item_text.lower()
    return sum(1 for term in terms if term.lower() in t)


def retrieve(items, terms, k=K):
    ranked = sorted(items, key=lambda it: (score(it["text"], terms), it["day"]), reverse=True)
    return [it for it in ranked if score(it["text"], terms) > 0][:k]


def answer(packet, predicate):
    cand = [it for it in packet if it["predicate"] == predicate]
    if not cand:
        return story.ABSTAIN
    best = max(cand, key=lambda it: (score(it["text"], packet_terms), it["day"]))
    return best["value"] if best["value"] is not None else story.ABSTAIN


packet_terms = []


def main():
    global packet_terms
    before = hash_real()
    sandbox = tempfile.mkdtemp(prefix="muse-memory-eval-")
    subprocess.run([sys.executable, os.path.join(HERE, "gen_corpus.py"), sandbox],
                   check=True, capture_output=True)
    results = {"baseline": [], "surgeon": []}
    tokens = {"baseline": {}, "surgeon": {}}
    try:
        for cp in story.CHECKPOINTS:
            base_entries = build_baseline(cp)
            claims, dormant_from = build_surgeon(cp)
            for q in [x for x in story.QUESTIONS if x[0] == cp]:
                _c, ability, terms, pred, target_day, gold = q
                eff = target_day or cp
                packet_terms = terms
                # baseline packet
                b_items = [{"day": e["day"], "predicate": e["predicate"],
                            "value": e["value"], "text": f"{e['predicate']} {e['text']}"}
                           for e in base_entries if e["day"] <= cp]
                b_packet = retrieve(b_items, terms)
                b_ans = answer(b_packet, pred)
                # surgeon packet: claims valid at the effective day and
                # on the surface at the checkpoint
                s_items = []
                for ci, c in enumerate(claims):
                    if c["valid_from"] > eff:
                        continue
                    if c["valid_to"] is not None and c["valid_to"] <= eff:
                        continue
                    if dormant_from.get(ci, 10**9) <= cp:
                        continue
                    s_items.append({"day": c["valid_from"], "predicate": c["predicate"],
                                    "value": c["value"],
                                    "text": f"{c['predicate']} {c['text']}"})
                s_packet = retrieve(s_items, terms)
                s_ans = answer(s_packet, pred)
                for name, ans, packet in (("baseline", b_ans, b_packet),
                                          ("surgeon", s_ans, s_packet)):
                    hist = story.all_values(pred)
                    results[name].append({
                        "checkpoint": cp, "ability": ability, "predicate": pred,
                        "gold": gold, "answer": ans,
                        "correct": ans == gold,
                        "stale": ans != gold and ans in hist,
                        "gold_in_packet": any(
                            it["predicate"] == pred and it["value"] == gold for it in packet),
                        "stale_in_packet": any(
                            it["predicate"] == pred and it["value"] in hist
                            and it["value"] != gold for it in packet),
                        "packet_tokens": sum(approx_tokens(it["text"]) for it in packet),
                    })
            tokens["baseline"][cp] = {
                "surface": sum(approx_tokens(e["text"]) for e in base_entries),
                "storage": sum(approx_tokens(e["text"]) for e in base_entries)}
            surf = sum(approx_tokens(c["text"]) for ci, c in enumerate(claims)
                       if c["valid_to"] is None and dormant_from.get(ci, 10**9) > cp)
            tokens["surgeon"][cp] = {
                "surface": surf,
                "storage": sum(approx_tokens(c["text"]) for c in claims)}
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    after = hash_real()

    def agg(rows):
        n = len(rows)
        return {"n": n,
                "accuracy": round(sum(r["correct"] for r in rows) / n, 3),
                "stale_rate": round(sum(r["stale"] for r in rows) / n, 3),
                "gold_in_packet": round(sum(r["gold_in_packet"] for r in rows) / n, 3),
                "stale_in_packet": round(sum(r["stale_in_packet"] for r in rows) / n, 3),
                "avg_packet_tokens": round(sum(r["packet_tokens"] for r in rows) / n, 1)}

    # derived-layer zombie: weekly regen from flat entries, visibility
    # read with a one-cycle (7 day) lag
    zombie_days = 0
    for d in range(1, story.DAYS + 1):
        regen = max([cd for cd in story.CONSOL_DAYS if cd <= d], default=None)
        derived = story.value_at("visibility", regen - 7) if regen and regen > 7 else None
        if derived is not None and derived != story.value_at("visibility", d):
            zombie_days += 1
    detected = None
    for sd in story.SURGERY_DAYS:
        regen = max([cd for cd in story.CONSOL_DAYS if cd <= sd], default=None)
        derived = story.value_at("visibility", regen - 7) if regen and regen > 7 else None
        if derived is not None and derived != story.value_at("visibility", sd):
            detected = sd
            break

    report = {"tier": 1, "k": K,
              "baseline": agg(results["baseline"]),
              "surgeon": agg(results["surgeon"]),
              "tokens": tokens,
              "zombie": {"derived_stale_days": zombie_days,
                         "surgeon_first_detected_day": detected},
              "real_files_unchanged": before == after,
              "rows": results}
    outdir = os.path.expanduser("~/workspace/muse-memory-eval")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "tier1_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: report[k] for k in
                      ("baseline", "surgeon", "tokens", "zombie", "real_files_unchanged")},
                     ensure_ascii=False, indent=2))
    return 0 if before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
