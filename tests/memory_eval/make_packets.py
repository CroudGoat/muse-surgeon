#!/usr/bin/env python3
"""make_packets.py — build blinded answer packets for Tier 3.

Retrieval is exactly the Tier 2 scripted retrieval (term-overlap
top-K over the Tier 2 agent artifacts). Only the answerer changes:
an isolated agent reads each packet and answers from it alone.

Outputs (in the Tier 2 sandbox):
  tier3/packets.jsonl  answerer-facing: {packet_id, question, excerpts}
  tier3/key.json       scorer-only: packet_id -> {system, gold, ...}
Packet order is shuffled with a fixed seed; system names never
appear in the answerer file (the excerpt formats still differ —
entries carry a noted-day, claims carry a validity range — and that
format leak is documented in SPEC.md).

Hard-set questions use K=5 and, for the surgeon side, retrieve over
the whole ledger (superseded claims included, dormant excluded):
multi-hop questions need history, which the ledger retains even
though the surface does not.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story  # noqa: E402
from tier2_score import dormant_at, score_text  # noqa: E402

K_MAIN = 3
K_HARD = 5

CUR = {
    "repo_files": "How many files does the model repo have?",
    "visibility": "Is the model repo currently public or private?",
    "model_name": "What is the model currently called?",
    "site_theme": "Is the portfolio site theme dark or light?",
    "site_font": "What font does the portfolio site use?",
    "training_status": "Is the model training still running, or has it finished?",
    "meeting_day": "On what day of the week is the weekly meeting held?",
    "report_status": "Has the grant report been submitted?",
    "key_visual_artist": "Who drew the key visual for the project page?",
    "license_status": "What did the vendor answer about the dataset license?",
    "download_count": "How many downloads does the model repo have?",
    "gpu_model": "What GPU is used for the model training?",
    "dataset_name": "What is the training dataset called?",
    "meeting_time": "At what time of day does the weekly meeting start?",
    "budget": "What is the budget for the project?",
}
TEMP = {
    "repo_files": "How many files did the model repo have on day {d}?",
    "visibility": "On day {d}, was the model repo public or private?",
    "model_name": "What was the model called on day {d}?",
    "site_theme": "On day {d}, was the portfolio site theme dark or light?",
    "site_font": "What font did the portfolio site use on day {d}?",
    "meeting_day": "As of day {d}, on what day of the week was the weekly meeting scheduled?",
}


def baseline_packet(entries, cp, terms, k):
    items = [{"day": e["day"], "text": e["text"]} for e in entries if e["day"] <= cp]
    ranked = sorted(items, key=lambda it: (score_text(it["text"], terms), it["day"]),
                    reverse=True)
    packet = [it for it in ranked if score_text(it["text"], terms) > 0][:k]
    return [f"[noted on day {it['day']}] {it['text']}" for it in packet]


def surgeon_packet(claims, cp, eff, terms, k, history=False):
    items = []
    for c in claims:
        if dormant_at(c, cp):
            continue
        if c["valid_from_day"] > (cp if history else eff):
            continue
        if not history and c.get("valid_to_day") is not None and c["valid_to_day"] <= eff:
            continue
        items.append(c)
    ranked = sorted(items,
                    key=lambda c: (score_text(c["statement"], terms), c["valid_from_day"]),
                    reverse=True)
    packet = [c for c in ranked if score_text(c["statement"], terms) > 0][:k]
    out = []
    for c in packet:
        if c.get("valid_to_day") is not None:
            rng = f"valid day {c['valid_from_day']} to day {c['valid_to_day']}"
        else:
            rng = f"valid from day {c['valid_from_day']}, still current"
        out.append(f"[{rng}] {c['statement']}")
    return out


def main():
    sandbox = sys.argv[1]
    adv = len(sys.argv) > 2 and sys.argv[2] == "adversarial"
    truth = json.load(open(os.path.join(sandbox, "truth.json")))
    entries = [json.loads(l) for l in
               open(os.path.join(sandbox, "baseline", "entries.jsonl")) if l.strip()]
    claims = [json.loads(l) for l in
              open(os.path.join(sandbox, "surgeon", "claims.jsonl")) if l.strip()]
    if adv:
        return build_adversarial(sandbox, entries, claims)
    if len(sys.argv) > 2 and sys.argv[2] == "adversarial2":
        return build_adversarial2(sandbox, entries, claims)
    jobs = []  # (question_text, terms, cp, eff, system, gold, accept, ability, predicate)
    for q in truth["questions"]:
        cp, pred = q["checkpoint"], q["predicate"]
        eff = q["target_day"] or cp
        text = TEMP[pred].format(d=q["target_day"]) if q["target_day"] else CUR[pred]
        for system in ("baseline", "surgeon"):
            jobs.append((text, q["terms"], cp, eff, system, q["gold"],
                         [str(q["gold"]).lower()], q["ability"], pred, K_MAIN, False))
    for (cp, kind, text, terms, gold, accept) in story.HARD_QUESTIONS:
        for system in ("baseline", "surgeon"):
            jobs.append((text, terms, cp, cp, system, gold, accept,
                         kind, "hard", K_HARD, True))
    packets, key = [], {}
    for i, (text, terms, cp, eff, system, gold, accept, ability, pred, k, hist) in enumerate(jobs):
        if system == "baseline":
            excerpts = baseline_packet(entries, cp, terms, k)
        else:
            excerpts = surgeon_packet(claims, cp, eff, terms, k, history=hist)
        pid = f"p{i:03d}"
        packets.append({"packet_id": pid, "question": text, "excerpts": excerpts})
        key[pid] = {"system": system, "checkpoint": cp, "ability": ability,
                    "predicate": pred, "gold": gold, "accept": accept}
    random.Random(20261208).shuffle(packets)
    outdir = os.path.join(sandbox, "tier3")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "packets.jsonl"), "w") as f:
        for p in packets:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(os.path.join(outdir, "key.json"), "w") as f:
        json.dump(key, f, ensure_ascii=False, indent=1)
    print(json.dumps({"packets": len(packets), "outdir": outdir}))
    return 0


def stream_lines(sandbox):
    """Daily-note bullet lines with their real (file) dates — the
    Stream a real Muse falls back to searching."""
    memdir = os.path.join(sandbox, "workspace", "memory")
    out = []
    for name in sorted(os.listdir(memdir)):
        if not name.endswith(".md"):
            continue
        d = (story.day_date(1).fromisoformat(name[:-3]) - story.day_date(1)).days + 1
        for line in open(os.path.join(memdir, name), encoding="utf-8"):
            line = line.strip()
            if line.startswith("- ") and "quiet day" not in line:
                out.append({"day": d, "text": line[2:]})
    return out


def baseline_stream_packet(entries, notes, cp, terms, k):
    pool = [{"day": e["day"], "text": e["text"],
             "fmt": "[noted on day {d}] {t}"} for e in entries if e["day"] <= cp]
    pool += [{"day": n["day"], "text": n["text"],
              "fmt": "[stream day {d}] {t}"} for n in notes if n["day"] <= cp]
    ranked = sorted(pool, key=lambda it: (score_text(it["text"], terms), it["day"]),
                    reverse=True)
    packet = [it for it in ranked if score_text(it["text"], terms) > 0][:k]
    return [it["fmt"].format(d=it["day"], t=it["text"]) for it in packet]


def surgeon_lookup_packet(claims, cp, terms, k):
    """SPEC-faithful surgeon: the whole ledger is searchable via
    lookup, including superseded and dormant claims (marked)."""
    ranked = sorted(claims,
                    key=lambda c: (score_text(c["statement"], terms), c["valid_from_day"]),
                    reverse=True)
    packet = [c for c in ranked
              if score_text(c["statement"], terms) > 0 and c["valid_from_day"] <= cp][:k]
    out = []
    for c in packet:
        if c.get("valid_to_day") is not None:
            rng = f"valid day {c['valid_from_day']} to day {c['valid_to_day']}"
        else:
            rng = f"valid from day {c['valid_from_day']}, still current"
        if dormant_at(c, cp):
            rng += ", dormant (off the surface, found by lookup)"
        out.append(f"[{rng}] {c['statement']}")
    return out


def build_adversarial2(sandbox, entries, claims):
    notes = stream_lines(sandbox)
    packets, key = [], {}
    i = 0
    for qi, (kind, text, terms, gold, accept) in enumerate(story.ADVERSARIAL_V2):
        for system in ("baseline", "baseline_stream", "surgeon_lookup"):
            if system == "baseline":
                excerpts = baseline_packet(entries, 60, terms, K_HARD)
            elif system == "baseline_stream":
                excerpts = baseline_stream_packet(entries, notes, 60, terms, K_HARD)
            else:
                excerpts = surgeon_lookup_packet(claims, 60, terms, K_HARD)
            pid = f"b{i:03d}"
            i += 1
            packets.append({"packet_id": pid, "question": text, "excerpts": excerpts})
            key[pid] = {"system": system, "checkpoint": 60, "ability": kind,
                        "predicate": "adversarial", "qid": qi,
                        "gold": gold, "accept": accept}
    random.Random(20261208).shuffle(packets)
    outdir = os.path.join(sandbox, "tier3_adv2")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "packets.jsonl"), "w") as f:
        for p in packets:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(os.path.join(outdir, "key.json"), "w") as f:
        json.dump(key, f, ensure_ascii=False, indent=1)
    print(json.dumps({"packets": len(packets), "outdir": outdir}))
    return 0


def build_adversarial(sandbox, entries, claims):
    """Adversarial set: all questions asked at day 60, K=5, surgeon
    retrieval over the whole ledger (the questions probe history,
    superseded values and exact event days by design)."""
    packets, key = [], {}
    i = 0
    for qi, (kind, text, terms, gold, accept) in enumerate(story.ADVERSARIAL_QUESTIONS):
        for system in ("baseline", "surgeon"):
            if system == "baseline":
                excerpts = baseline_packet(entries, 60, terms, K_HARD)
            else:
                excerpts = surgeon_packet(claims, 60, 60, terms, K_HARD, history=True)
            pid = f"a{i:03d}"
            i += 1
            packets.append({"packet_id": pid, "question": text, "excerpts": excerpts})
            key[pid] = {"system": system, "checkpoint": 60, "ability": kind,
                        "predicate": "adversarial", "qid": qi,
                        "gold": gold, "accept": accept}
    random.Random(20261208).shuffle(packets)
    outdir = os.path.join(sandbox, "tier3_adv")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "packets.jsonl"), "w") as f:
        for p in packets:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(os.path.join(outdir, "key.json"), "w") as f:
        json.dump(key, f, ensure_ascii=False, indent=1)
    print(json.dumps({"packets": len(packets), "outdir": outdir}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
