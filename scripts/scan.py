#!/usr/bin/env python3
"""scan.py — muse-surgeon Phase 1 scanner and utility modes. Stdlib only.

Default mode (read-only): fingerprints + Stream events + deterministic
detectors over claims.jsonl and MEMORY.md. Writes nothing.

Modes:
  --full                     scan all Stream files (default: since last surgery)
  --since YYYY-MM-DD         scan Stream files from this date
  --lookup KEYWORD           file-wide keyword search over all Stream files,
                             output carries the DO_NOT_REEXTRACT marker and the
                             recall is appended to access_log.jsonl (a write;
                             suppress with --no-log)
  --validate-claims FILE     validate candidate claims (JSON list) per §3.3
  --verify-derived           check pending_derived_checks against Layer 4 files
  --export-markdown PATH     export all claims in claims.jsonl as Markdown
"""
import argparse
import json
import os
import re
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import (load_state, load_claims, fingerprint, parse_time, now_jst,
                     activation, is_dormant_candidate, normalize_text,
                     normalized_with_line_map, access_log_path, emit, JST)

COMPLETION_WORDS = ["completed", "resolved", "superseded", "cancelled", "done",
                    "finished", "完了", "済み", "終了", "却下", "中止", "解消"]
# Sentences carrying these are plans/negations, not completions: a subject
# co-occurring with them must not raise a state-update candidate.
NEGATION_PLAN_WORDS = ["未完了", "完了予定", "未定", "未実施", "未着手", "まだ",
                       "予定", "見込み", "保留", "つもり", "not yet", "pending",
                       "planned", "to be done", "will be"]
STAMP_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?")
# A stamp counts as an event timestamp only in a structural position:
# start of line (after markdown markers / an opening bracket) or in a
# heading. Dates mentioned mid-sentence are references, not events.
_LEAD_RE = re.compile(r"^\s{0,3}(#{1,6}\s+|[-*+]\s+(\[[ xX]\]\s+)?|>\s?|\d+\.\s+|\[)?")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s")
# Blocks the runtime inserts mid-file (demotions, verified extractions)
# carry their own clocks (often UTC) and section-local ordering.
INSERTED_BLOCK_MARKERS = ("Demoted from MEMORY.md", "Verified extraction",
                          "verified extraction")
MARKER = "[RECALLED_FROM_HISTORY: DO_NOT_REEXTRACT]"


def layer_files(root):
    files = {"layer1": [], "layer3": [], "layer4": []}
    for name in ("SOUL.md", "IDENTITY.md", "AGENTS.md",
                 "PROACTIVE_PREFERENCES.md", "USER.md"):
        p = os.path.join(root, name)
        if os.path.exists(p):
            files["layer1"].append(p)
    mem = os.path.join(root, "MEMORY.md")
    if os.path.exists(mem):
        files["layer3"].append(mem)
    candidates = [
        os.path.join(root, "dreams", "alignment", "derived", "ALIGNMENT_SYNTHESIS.md"),
        os.path.join(root, "memory", "bank"),
        os.path.join(root, "memory", "people"),
        os.path.join(root, "memory", "groups"),
    ]
    for c in candidates:
        if os.path.isdir(c):
            for dirpath, _dirs, fnames in os.walk(c):
                for fn in sorted(fnames):
                    if fn.endswith(".md"):
                        files["layer4"].append(os.path.join(dirpath, fn))
        elif os.path.exists(c):
            files["layer4"].append(c)
    return files


def stream_files(root, since=None):
    d = os.path.join(root, "memory")
    out = []
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        m = re.match(r"(\d{4}-\d{2}-\d{2})\.md$", fn)
        if not m:
            continue
        if since and m.group(1) < since:
            continue
        out.append(os.path.join(d, fn))
    return out


def _stamp_position(line):
    """Return the STAMP_RE match if the stamp sits in a structural
    position (line lead after markdown markers, or anywhere in a
    heading); otherwise None. Mid-sentence date mentions return None."""
    lead = _LEAD_RE.match(line)
    rest = line[lead.end():] if lead else line
    if rest.startswith("["):
        rest = rest[1:]
    m = STAMP_RE.match(rest)
    if m:
        return m
    if _HEADING_RE.match(line):
        # Only a date the heading STARTS with is its event stamp; dates
        # inside heading text (e.g. "(work done 2026-11-25-26)") are
        # references, not stamps.
        head = _HEADING_RE.sub("", line).lstrip()
        if head.startswith("["):
            head = head[1:]
        return STAMP_RE.match(head)
    return None


def parse_stream_events(paths):
    events, warnings = [], []
    for path in paths:
        file_date = os.path.basename(path)[:10]
        last_minutes = None
        in_inserted_block = False
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        for i, line in enumerate(lines, start=1):
            if _HEADING_RE.match(line):
                # A new section restarts the ordering chain; inserted
                # runtime blocks are ordered within themselves only.
                last_minutes = None
                in_inserted_block = any(mk in line for mk in INSERTED_BLOCK_MARKERS)
            m = _stamp_position(line)
            if not m:
                continue
            stamp_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            minutes = None
            if m.group(4):
                minutes = int(m.group(4)) * 60 + int(m.group(5))
                if "UTC" in line:
                    minutes = (minutes + 9 * 60) % (24 * 60)  # normalise to JST
            events.append({"file": path, "line_no": i,
                           "timestamp": stamp_date + (f" {m.group(4)}:{m.group(5)}" if m.group(4) else ""),
                           "text": line.strip()[:200]})
            if in_inserted_block:
                continue  # inserted blocks legitimately carry other dates
            if stamp_date != file_date and abs(
                    (parse_time(stamp_date) - parse_time(file_date)).days) > 1:
                warnings.append({"file": path, "line_no": i,
                                 "kind": "file_date_mismatch",
                                 "detail": f"stamp {stamp_date} vs file {file_date}"})
            if minutes is not None and not _HEADING_RE.match(line):
                if last_minutes is not None and minutes < last_minutes - 120:
                    warnings.append({"file": path, "line_no": i,
                                     "kind": "timestamp_reversal",
                                     "detail": "timestamp goes backwards within section"})
                last_minutes = minutes
    return events, warnings


def numbers_in(text):
    return re.findall(r"\d+(?:\.\d+)?", text or "")


def memory_entries(memory_lines):
    """Group MEMORY.md lines into entries: a top-level bullet plus its
    continuation lines, or a standalone paragraph block. Returns a list
    of (start_line_no, text)."""
    entries, cur = [], None
    for i, line in enumerate(memory_lines, start=1):
        if line.startswith("## "):
            if cur:
                entries.append(cur)
                cur = None
            continue
        if line.startswith("- "):
            if cur:
                entries.append(cur)
            cur = [i, line[2:].strip()]
        elif cur is not None and line.strip():
            cur[1] += " " + line.strip()
        elif cur is not None:
            entries.append(cur)
            cur = None
        elif line.strip() and not line.startswith(("#", "_", "<!--")):
            cur = [i, line.strip()]
    if cur:
        entries.append(cur)
    return entries


_TERM_SPLIT = re.compile(r"[^0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff]+")
_TERM_STOP = {"cloud", "memo", "from", "entry", "with", "that", "this",
              "then", "later", "also", "have", "been", "were", "will",
              "2024", "2025", "2026", "2027"}


def key_terms(claim):
    """Salient terms for subject matching: full subject/aliases plus
    their content tokens and the statement's leading tokens. Generic
    words and pure dates are dropped so one shared common word cannot
    make every claim look grounded."""
    terms = set()
    texts = [claim.get("subject") or ""] + list(claim.get("subject_aliases") or [])
    texts.append((claim.get("statement") or "")[:120])
    for s in texts:
        if s and len(s) >= 4:
            terms.add(s)
        for tok in _TERM_SPLIT.split(s or ""):
            if not tok or tok.lower() in _TERM_STOP:
                continue
            if tok.isdigit():
                continue
            if re.search(r"[A-Za-z]", tok) and len(tok) < 4:
                continue
            if len(tok) < 2:
                continue
            terms.add(tok)
    return terms


def detect(claims, events, memory_text, memory_lines, stream_text_all):
    """Deterministic detectors (Tier A). Returns dict of candidate lists."""
    now = now_jst()
    out = {"unregistered_active": [], "conflict_candidates": [],
           "state_update_candidates": [], "warnings": [],
           "dormant_candidates": [], "orphan_claims": []}

    # unregistered_active: MEMORY.md ENTRIES (bullet + continuations, or
    # paragraph blocks) not covered by any claim statement. Entry-level
    # matching keeps multi-line entries from fragmenting into per-line
    # false positives.
    statements_norm = [normalize_text(c.get("statement", "")) for c in claims]
    # Split claims paraphrase their entry, so prefix matching cannot see
    # them; an entry is also covered when a claim's source_refs point at
    # the entry's start line.
    ref_lines = set()
    for c in claims:
        for r in c.get("source_refs") or []:
            mm = re.search(r"MEMORY\.md#L(\d+)", r)
            if mm:
                ref_lines.add(int(mm.group(1)))
    for start_line, entry_text in memory_entries(memory_lines):
        if len(entry_text.strip()) < 12:
            continue
        norm = normalize_text(entry_text)
        if not norm:
            continue
        covered = start_line in ref_lines or \
            any(norm[:40] in st or st[:40] in norm for st in statements_norm if st)
        if not covered:
            out["unregistered_active"].append({"line_no": start_line, "text": entry_text[:200],
                                               "origin_guess": "runtime_direct"})

    # conflict candidates: same subject+predicate, both valid, different numbers/statement
    active = [c for c in claims if c.get("status") == "active" and not c.get("valid_to")]
    for a_i in range(len(active)):
        for b_i in range(a_i + 1, len(active)):
            a, b = active[a_i], active[b_i]
            subj_a = {a.get("subject")} | set(a.get("subject_aliases") or [])
            subj_b = {b.get("subject")} | set(b.get("subject_aliases") or [])
            if not (subj_a & subj_b):
                continue
            if a.get("predicate") != b.get("predicate"):
                continue
            if a.get("statement") != b.get("statement"):
                out["conflict_candidates"].append(
                    {"a": a.get("claim_id"), "b": b.get("claim_id"),
                     "subject": a.get("subject"), "predicate": a.get("predicate")})

    # state-update candidates: the subject (or an alias) and a completion
    # word must co-occur in the SAME sentence/line unit of the recent
    # Stream, and that unit must not be a plan/negation ("未完了",
    # "完了予定", "pending", ...). A different number in such a unit,
    # in a count context, also counts.
    recent_text = stream_text_all[-200000:]
    units = [u.strip() for u in re.split(r"(?<=[。.!?])\s*|\n", recent_text) if u.strip()]
    for c in active:
        names = [c.get("subject") or ""] + list(c.get("subject_aliases") or [])
        names = [n for n in names if n]
        if not names:
            continue
        stmt_nums = numbers_in(c.get("statement"))
        flagged = None
        for u in units:
            if not any(n in u for n in names):
                continue
            if any(w in u for w in NEGATION_PLAN_WORDS):
                continue
            if any(w in u for w in COMPLETION_WORDS):
                flagged = {"claim_id": c.get("claim_id"),
                           "reason": "completion_word_same_sentence"}
                break
            u_nums = numbers_in(u)
            if stmt_nums and u_nums and not set(u_nums) & set(stmt_nums):
                if any(w in u for w in ("ファイル", "files", "count", "件")):
                    flagged = {"claim_id": c.get("claim_id"),
                               "reason": "number_changed_same_sentence",
                               "stream_numbers": u_nums}
                    break
        if flagged:
            out["state_update_candidates"].append(flagged)

    # orphans: claim whose source_refs point at MEMORY.md only and whose
    # subject/statement key terms never appear in the Stream. Matching is
    # by salient terms, not the raw (possibly sentence-long) subject.
    for c in claims:
        refs = c.get("source_refs") or []
        terms = key_terms(c)
        in_stream = any(t in stream_text_all for t in terms)
        only_memory = all("MEMORY.md" in r for r in refs) if refs else True
        if only_memory and not in_stream:
            out["orphan_claims"].append({"claim_id": c.get("claim_id"),
                                         "note": "no Stream appearance; auto-demote forbidden"})

    # dormant candidates per ACT-R rule
    for c in claims:
        if is_dormant_candidate(c, now):
            out["dormant_candidates"].append(
                {"claim_id": c.get("claim_id"),
                 "activation": activation(c.get("access_timestamps"), now)})
    return out


def do_scan(root, full=False, since=None):
    layers = layer_files(root)
    state = load_state(root)
    if not full and since is None and state.get("last_surgery_at"):
        since = str(state["last_surgery_at"])[:10]
    sfiles = stream_files(root, None if full else since)
    fps = {}
    for group in ("layer1", "layer3", "layer4"):
        for p in layers[group]:
            fps[p] = fingerprint(p)
    for p in sfiles:
        fps[p] = fingerprint(p)

    events, warnings = parse_stream_events(sfiles)
    claims = load_claims(root)
    mem_path = os.path.join(root, "MEMORY.md")
    memory_text, memory_lines = "", []
    if os.path.exists(mem_path):
        with open(mem_path, encoding="utf-8", errors="replace") as f:
            memory_text = f.read()
        memory_lines = memory_text.splitlines()
    stream_all = ""
    for p in stream_files(root, None):
        with open(p, encoding="utf-8", errors="replace") as f:
            stream_all += f.read() + "\n"
    det = detect(claims, events, memory_text, memory_lines, stream_all)
    det["warnings"] = warnings + det["warnings"]
    return {"fingerprints": fps, "stream_events": events,
            "stream_warnings": det.pop("warnings"),
            "claims_loaded": len(claims), **det,
            "limits": ["activation is a proxy from observable mentions only",
                       "re-extraction guard binds this skill's sessions only"]}


def do_lookup(root, keyword, log=True):
    hits = []
    for p in stream_files(root, None):
        with open(p, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        for i, line in enumerate(lines, start=1):
            if keyword.lower() in line.lower():
                hits.append({"file": p, "line_no": i, "text": line.strip()[:300]})
    if log and hits:
        os.makedirs(os.path.dirname(access_log_path(root)), exist_ok=True)
        with open(access_log_path(root), "a", encoding="utf-8") as f:
            f.write(json.dumps({"keyword": keyword, "hits": len(hits),
                                "at": now_jst().isoformat()}, ensure_ascii=False) + "\n")
    return {"marker": MARKER, "keyword": keyword, "hits": hits,
            "note": "Recalled history. Do not re-extract as new facts."}


def validate_claims(root, candidates):
    """§3.3 step 2: file-wide normalised quote grounding; lines are hints."""
    results = []
    cache = {}
    for cand in candidates:
        refs = cand.get("source_refs") or []
        quote_norm = normalize_text(cand.get("quote", ""))
        outcome = {"claim": cand.get("statement"), "status": "fail",
                   "resolved_source_ref": None, "warnings": []}
        found = None  # (distance_to_hint, file, start_line, end_line, n_matches)
        for ref in refs:
            m = re.match(r"(.+?)(?:#L(\d+))?$", ref)
            fpath = m.group(1)
            hint = int(m.group(2)) if m.group(2) else None
            if not os.path.isabs(fpath):
                fpath = os.path.join(root, fpath)
            if not os.path.exists(fpath):
                continue
            if fpath not in cache:
                with open(fpath, encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                cache[fpath] = normalized_with_line_map(raw)
            norm_text, line_map = cache[fpath]
            if not quote_norm:
                continue
            starts = []
            pos = norm_text.find(quote_norm)
            while pos != -1:
                starts.append(pos)
                pos = norm_text.find(quote_norm, pos + 1)
            if not starts:
                continue
            def line_of(p):
                return line_map[min(p, len(line_map) - 1)] if line_map else 1
            match_lines = [(line_of(s), line_of(s + len(quote_norm) - 1)) for s in starts]
            if hint is None:
                chosen = match_lines[0]
                dist = 0
            else:
                chosen = min(match_lines, key=lambda lr: abs(lr[0] - hint))
                dist = abs(chosen[0] - hint)
            if found is None or dist < found[0]:
                found = (dist, fpath, chosen[0], chosen[1], len(match_lines), hint)
        if found is None:
            outcome["status"] = "fail"
            outcome["warnings"].append("quote not found in any source file")
        else:
            dist, fpath, sl, el, nmatch, hint = found
            outcome["resolved_source_ref"] = f"{fpath}#L{sl}-L{el}"
            if hint is not None and dist > 0:
                outcome["warnings"].append(f"hint line off by {dist} lines (resolved)")
            if len(quote_norm) < 8:
                outcome["status"] = "deferred"
                outcome["warnings"].append("quote too short to ground a specific claim (<8 chars)")
            elif len(quote_norm) < 20 and dist > 50:
                outcome["status"] = "deferred"
                outcome["warnings"].append("short quote matched far from hint; needs confirmation")
            elif nmatch > 1 and dist > 50:
                outcome["status"] = "deferred"
                outcome["warnings"].append("multiple matches, none near hint; ambiguous")
            else:
                outcome["status"] = "pass"
        results.append(outcome)
    passed = sum(1 for r in results if r["status"] == "pass")
    return {"results": results,
            "quote_grounding_rate": (passed / len(results)) if results else 1.0}


def do_verify_derived(root):
    state = load_state(root)
    pending = state.get("pending_derived_checks", [])
    layers = layer_files(root)
    results = []
    for chk in pending:
        topic = chk.get("topic", "")
        keywords = chk.get("keywords") or [topic]
        still = []
        for p in layers["layer4"]:
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read()
            if any(k in text for k in keywords) and chk.get("stale_phrase", "") in text:
                still.append(p)
        dl = parse_time(chk.get("deadline"))
        results.append({"topic": topic, "still_present_in": still,
                        "resolved": not still,
                        "overdue": bool(dl and now_jst() > dl and still)})
    return {"pending_derived_checks": results}


def do_export_markdown(root, out_path):
    claims = load_claims(root)
    lines = ["# muse-surgeon claim export", ""]
    for c in claims:
        lines.append(f"## {c.get('claim_id')} [{c.get('status')}] {c.get('subject')} / {c.get('predicate')}")
        lines.append("")
        lines.append(c.get("statement", ""))
        lines.append("")
        lines.append(f"- valid: {c.get('valid_from')} .. {c.get('valid_to')}")
        lines.append(f"- sources: {', '.join(c.get('source_refs') or [])}")
        lines.append("")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {"exported_claims": len(claims), "out_path": out_path}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--since", default=None)
    ap.add_argument("--lookup", default=None)
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--validate-claims", default=None)
    ap.add_argument("--verify-derived", action="store_true")
    ap.add_argument("--export-markdown", default=None)
    args = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(args.root)) if args.root else os.path.expanduser("~")

    if args.lookup:
        emit(do_lookup(root, args.lookup, log=not args.no_log))
    elif args.validate_claims:
        with open(args.validate_claims, encoding="utf-8") as f:
            candidates = json.load(f)
        emit(validate_claims(root, candidates))
    elif args.verify_derived:
        emit(do_verify_derived(root))
    elif args.export_markdown:
        emit(do_export_markdown(root, args.export_markdown))
    else:
        emit(do_scan(root, full=args.full, since=args.since))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
