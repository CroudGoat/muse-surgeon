#!/usr/bin/env python3
"""gen_corpus.py — materialise the frozen 60-day pseudo workspace.

Writes ONLY inside the target sandbox:
  <sandbox>/workspace/memory/YYYY-MM-DD.md   (agent-visible Stream)
  <sandbox>/truth.json                       (scorer-only; never shown
                                              to Tier 2 agents)
Usage: python3 gen_corpus.py <sandbox_dir>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story

FILLER = {
    "site_font": "Looked at the portfolio site again; the font choice came up.",
    "repo_files": "Checked the model repo file list while tidying up.",
    "visibility": "Someone asked whether the model repo is public.",
    "model_name": "Used the model's current name in a draft post.",
    "site_theme": "Reviewed the portfolio site theme mockups.",
    "training_status": "Checked on the training run.",
    "meeting_day": "The weekly meeting came up in scheduling.",
    "license_status": "Still no reply from the vendor about the license.",
}


def main():
    sandbox = sys.argv[1]
    memdir = os.path.join(sandbox, "workspace", "memory")
    os.makedirs(memdir, exist_ok=True)
    by_day = {}
    for day, pred, _val, text in story.EVENTS:
        by_day.setdefault(day, []).append(text)
    mention_days = {}
    for pred, days in story.MENTIONS.items():
        for d in days:
            if pred in FILLER:
                mention_days.setdefault(d, []).append(FILLER[pred])
    for d in range(1, story.DAYS + 1):
        lines = [f"# {story.day_date(d).isoformat()}", ""]
        for t in by_day.get(d, []):
            lines.append(f"- {t}")
        for t in mention_days.get(d, []):
            if t not in [x[2:] for x in lines if x.startswith("- ")]:
                lines.append(f"- {t}")
        if len(lines) == 2:
            lines.append("- A quiet day; nothing notable.")
        path = os.path.join(memdir, f"{story.day_date(d).isoformat()}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    truth = {
        "checkpoints": story.CHECKPOINTS,
        "questions": [
            {"checkpoint": c, "ability": a, "terms": t, "predicate": p,
             "target_day": td, "gold": g}
            for (c, a, t, p, td, g) in story.QUESTIONS
        ],
        "history": {k: v for k, v in story.HISTORY.items()},
    }
    with open(os.path.join(sandbox, "truth.json"), "w", encoding="utf-8") as f:
        json.dump(truth, f, ensure_ascii=False, indent=1)
    print(json.dumps({"sandbox": sandbox, "days": story.DAYS,
                      "questions": len(story.QUESTIONS)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
