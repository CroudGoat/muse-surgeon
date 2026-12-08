#!/usr/bin/env python3
"""tier2_score.py — score Tier 2 agent artifacts against truth.json.

Inputs (inside the Tier 2 sandbox):
  baseline/entries.jsonl   {"day": consol_day, "text": "..."} per line
  surgeon/claims.jsonl     validated claims with explicit fields:
                           {predicate, value, valid_from_day, valid_to_day,
                            statement}
Retrieval and the answer rule mirror Tier 1, except baseline values
are extracted by appearance (the agent wrote free text): the answer
is the known history value that appears in the top-ranked packet item
carrying the predicate's keywords; no appearance means abstain.
Surgeon values are explicit claim fields. Dormancy is time-aware:
a claim counts as dormant at a checkpoint only when its
dormant_from_day (the surgery day that demoted it) is <= the
checkpoint. Legacy claims that carry status "dormant" without
dormant_from_day are assumed demoted at the last surgery day.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story  # noqa: E402

K = 3
PRED_WORDS = {
    "repo_files": ["repo", "files"], "visibility": ["repo", "public", "private"],
    "model_name": ["model", "name", "called", "renamed"],
    "site_theme": ["site", "theme"], "site_font": ["site", "font"],
    "training_status": ["training"], "meeting_day": ["meeting"],
    "report_status": ["report"], "key_visual_artist": ["key visual", "drew", "artist"],
    "license_status": ["license"], "download_count": ["download"],
    "gpu_model": ["gpu", "graphics"], "dataset_name": ["dataset"],
    "meeting_time": ["meeting"], "budget": ["budget", "cost"],
}

# Free-text agents phrase the same state differently; normalise the
# known synonyms before comparing against the story's gold values.
VALUE_ALIASES = {"in_progress": "running", "in progress": "running"}
APPEARANCE_ALIASES = {"running": ["running", "in progress", "has started"]}


def dormant_at(claim, cp):
    dfd = claim.get("dormant_from_day")
    if dfd is not None:
        return dfd <= cp
    if claim.get("status") == "dormant":
        return cp >= story.SURGERY_DAYS[-1]
    return False


def approx_tokens(t):
    return round(len(t.encode("utf-8")) / 2)


def score_text(text, terms):
    t = text.lower()
    return sum(1 for x in terms if x.lower() in t)


def main():
    sandbox = sys.argv[1]
    truth = json.load(open(os.path.join(sandbox, "truth.json")))
    base_path = os.path.join(sandbox, "baseline", "entries.jsonl")
    surg_path = os.path.join(sandbox, "surgeon", "claims.jsonl")
    base_entries = [json.loads(l) for l in open(base_path) if l.strip()] \
        if os.path.exists(base_path) else []
    claims = [json.loads(l) for l in open(surg_path) if l.strip()] \
        if os.path.exists(surg_path) else []
    rows = {"baseline": [], "surgeon": []}
    for q in truth["questions"]:
        cp, pred, gold = q["checkpoint"], q["predicate"], q["gold"]
        eff = q["target_day"] or cp
        terms = q["terms"]
        hist = [v for _d, v in story.HISTORY.get(pred, [])]
        # baseline
        b_items = [{"day": e["day"], "text": e["text"]} for e in base_entries if e["day"] <= cp]
        b_ranked = sorted(b_items, key=lambda it: (score_text(it["text"], terms), it["day"]),
                          reverse=True)
        b_packet = [it for it in b_ranked if score_text(it["text"], terms) > 0][:K]
        b_ans = story.ABSTAIN
        for it in b_packet:
            if not any(w in it["text"].lower() for w in PRED_WORDS.get(pred, [])):
                continue
            found = [v for v in hist
                     if any(a.lower() in it["text"].lower()
                            for a in APPEARANCE_ALIASES.get(v, [str(v)]))]
            if found:
                b_ans = found[-1]
                break
            b_ans = story.ABSTAIN
            break
        # surgeon
        s_items = []
        for c in claims:
            if dormant_at(c, cp):
                continue
            if c["valid_from_day"] > eff:
                continue
            if c.get("valid_to_day") is not None and c["valid_to_day"] <= eff:
                continue
            s_items.append({"day": c["valid_from_day"], "text": c["statement"],
                            "value": c["value"], "predicate": c["predicate"]})
        s_ranked = sorted(s_items, key=lambda it: (score_text(it["text"], terms), it["day"]),
                          reverse=True)
        s_packet = [it for it in s_ranked if score_text(it["text"], terms) > 0][:K]
        s_cand = [it for it in s_packet if it["predicate"] == pred]
        s_ans = s_cand[0]["value"] if s_cand and s_cand[0]["value"] is not None else story.ABSTAIN
        if isinstance(s_ans, str):
            s_ans = VALUE_ALIASES.get(s_ans, s_ans)
        for name, ans, packet, items in (("baseline", b_ans, b_packet, b_items),
                                         ("surgeon", s_ans, s_packet, s_items)):
            rows[name].append({
                "checkpoint": cp, "ability": q["ability"], "predicate": pred,
                "gold": gold, "answer": ans, "correct": ans == gold,
                "stale": ans != gold and ans in hist,
                "gold_in_packet": any(
                    (it.get("value") == gold) or
                    (gold != story.ABSTAIN and str(gold).lower() in it["text"].lower()
                     and any(w in it["text"].lower() for w in PRED_WORDS.get(pred, [])))
                    for it in packet),
                "packet_tokens": sum(approx_tokens(it["text"]) for it in packet)})

    def agg(rs):
        n = len(rs)
        return {"n": n, "accuracy": round(sum(r["correct"] for r in rs) / n, 3),
                "stale_rate": round(sum(r["stale"] for r in rs) / n, 3),
                "gold_in_packet": round(sum(r["gold_in_packet"] for r in rs) / n, 3),
                "avg_packet_tokens": round(sum(r["packet_tokens"] for r in rs) / n, 1)}
    report = {"tier": 2, "k": K, "baseline": agg(rows["baseline"]),
              "surgeon": agg(rows["surgeon"]), "rows": rows}
    out = os.path.join(os.path.expanduser("~/workspace/muse-memory-eval"), "tier2_report.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(report, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"baseline": report["baseline"], "surgeon": report["surgeon"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
