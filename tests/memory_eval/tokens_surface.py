#!/usr/bin/env python3
"""tokens_surface.py — day-60 surface / storage tokens per arm.

Surface = what is routinely held in context. Storage = everything
the design keeps on disk (statement/entry text only; the ledger's
JSON structure overhead is excluded, as in Tier 1).
  baseline:        surface = storage = consolidated entries
  baseline_stream: surface = entries; storage = entries + Stream
  surgeon_lookup:  surface = active non-dormant claim statements;
                   storage = all claim statements
Usage: python3 tokens_surface.py <sandbox>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tier2_score import dormant_at  # noqa: E402
from make_packets import stream_lines  # noqa: E402


def tok(t):
    return round(len(t.encode("utf-8")) / 2)


def main():
    sandbox = sys.argv[1]
    entries = [json.loads(l) for l in
               open(os.path.join(sandbox, "baseline", "entries.jsonl")) if l.strip()]
    claims = [json.loads(l) for l in
              open(os.path.join(sandbox, "surgeon", "claims.jsonl")) if l.strip()]
    notes = stream_lines(sandbox)
    e_tok = sum(tok(e["text"]) for e in entries)
    n_tok = sum(tok(n["text"]) for n in notes)
    surf = sum(tok(c["statement"]) for c in claims
               if c.get("valid_to_day") is None and not dormant_at(c, 60))
    stor = sum(tok(c["statement"]) for c in claims)
    print(json.dumps({
        "baseline": {"surface": e_tok, "storage": e_tok},
        "baseline_stream": {"surface": e_tok, "storage": e_tok + n_tok},
        "surgeon_lookup": {"surface": surf, "storage": stor},
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
