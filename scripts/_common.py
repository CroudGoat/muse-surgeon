"""Shared helpers for muse-surgeon scripts. Python stdlib only."""
import hashlib
import json
import math
import os
import re
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
EPSILON_DAYS = 0.0417  # 1 hour; see references/forgetting-policy.md
DECAY_D = 0.5


def resolve_root(root_arg=None):
    if root_arg:
        return os.path.abspath(os.path.expanduser(root_arg))
    return os.path.expanduser("~")


def runtime_dir(root):
    return os.path.join(root, "workspace", "muse-surgeon")


def state_path(root):
    return os.path.join(runtime_dir(root), "state.json")


def claims_path(root):
    return os.path.join(runtime_dir(root), "claims.jsonl")


def access_log_path(root):
    return os.path.join(runtime_dir(root), "access_log.jsonl")


def load_state(root):
    p = state_path(root)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"interval_days": 14, "last_surgery_at": None,
            "pending_derived_checks": [], "history": []}


def save_state(root, state):
    os.makedirs(runtime_dir(root), exist_ok=True)
    with open(state_path(root), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_claims(root):
    p = claims_path(root)
    claims = []
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    claims.append(json.loads(line))
    return claims


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(path):
    data = open(path, "rb").read()
    text = data.decode("utf-8", errors="replace")
    return {"path": path, "sha256": hashlib.sha256(data).hexdigest(),
            "chars": len(text), "bytes": len(data),
            "approx_tokens": round(len(data) / 2)}


def parse_time(s):
    """Parse ISO or 'YYYY-MM-DD HH:MM JST' style stamps to aware datetime."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return datetime.fromtimestamp(s, tz=JST)
    s = str(s).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z"):
        try:
            return datetime.strptime(s.replace("+09:00", "+0900").replace("Z", "+0000"), fmt)
        except ValueError:
            pass
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mm = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        return datetime(y, mo, d, hh, mm, ss, tzinfo=JST)
    return None


def now_jst():
    return datetime.now(JST)


def activation(access_timestamps, now=None):
    """ACT-R base-level activation. t in DAYS, d=0.5, epsilon=1h.
    See references/forgetting-policy.md."""
    if now is None:
        now = now_jst()
    total = 0.0
    for ts in access_timestamps or []:
        t = parse_time(ts)
        if t is None:
            continue
        age_days = (now - t).total_seconds() / 86400.0
        total += max(age_days, EPSILON_DAYS) ** (-DECAY_D)
    if total <= 0:
        return None
    return math.log(total)


def is_dormant_candidate(claim, now=None):
    """Dormant rule (forgetting-policy): (a) last access >= 21 days ago,
    (b) B_i < -1.0, (c) not protected."""
    if now is None:
        now = now_jst()
    if claim.get("pinned"):
        return False
    if claim.get("status") != "active":
        return False
    if claim.get("claim_type") in ("prohibition", "procedure"):
        return False
    rec = parse_time(claim.get("recorded_at"))
    if rec and (now - rec).days < 7:
        return False
    stamps = [parse_time(s) for s in claim.get("access_timestamps") or []]
    stamps = [s for s in stamps if s]
    if not stamps:
        return False
    if (now - max(stamps)).days < 21:
        return False
    b = activation(claim.get("access_timestamps"), now)
    return b is not None and b < -1.0


_MD_LINE_START = re.compile(r"^\s{0,3}(#{1,6}\s+|[-*+]\s+(\[[ xX]\]\s+)?|>\s?|\d+\.\s+)")
_MD_INLINE_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def normalize_text(text):
    """Normalise markdown for quote grounding (references/extraction-rules.md).

    Removes line-start structural markers and inline ` ** __, keeps link
    text only, collapses all whitespace runs (incl. newlines) to one space.
    Meaning-bearing characters (digits, punctuation, kana/kanji) are kept.
    """
    out_lines = []
    for line in text.splitlines():
        line = _MD_LINE_START.sub("", line)
        line = _MD_INLINE_LINK.sub(r"\1", line)
        line = line.replace("`", "").replace("**", "").replace("__", "")
        out_lines.append(line)
    return re.sub(r"\s+", " ", " ".join(out_lines)).strip()


def normalized_with_line_map(text):
    """Return (normalized_text, line_of_char) mapping each normalised char
    index to its 1-based source line number."""
    chars = []
    line_map = []
    prev_space = True  # also strips leading whitespace
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = _MD_LINE_START.sub("", raw)
        line = _MD_INLINE_LINK.sub(r"\1", line)
        line = line.replace("`", "").replace("**", "").replace("__", "")
        for ch in line:
            if ch.isspace():
                if not prev_space:
                    chars.append(" ")
                    line_map.append(lineno)
                    prev_space = True
            else:
                chars.append(ch)
                line_map.append(lineno)
                prev_space = False
        # line break acts as whitespace
        if not prev_space:
            chars.append(" ")
            line_map.append(lineno)
            prev_space = True
    if chars and chars[-1] == " ":
        chars.pop()
        line_map.pop()
    return "".join(chars), line_map


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
