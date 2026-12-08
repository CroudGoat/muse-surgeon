#!/usr/bin/env python3
"""apply_patch.py — muse-surgeon Phase 4 executor. Stdlib only.

Safety order:
  1. SHA-256 check of every target against --expected-hashes.
     Any mismatch -> change nothing, exit non-zero.
  2. Backup all targets to workspace/muse-surgeon/backups/<timestamp>/.
  3. Apply replacements and Stream appends.
  4. Read-back verification: re-read every written file and compare with the
     intended content (must be 100%).
  5. Update state.json last_surgery_at + history.

Manifest JSON format:
{
  "files": {"<abs or root-relative target path>": "<abs path of temp file with new content>"},
  "appends": {"<target path>": "<text to append at end>"},
  "claims_file": "<optional path of a claims.jsonl to install at commit time>",
  "summary": "short text recorded in state history"
}
Expected-hashes JSON format: {"<target path>": "<sha256 hex>", ...}
Paths in the manifest may be absolute or relative to --root.

Two-stage external-edit mode (for runtime-guarded files such as MEMORY.md,
which the runtime refuses to overwrite or rename from a script):
  --stage            TOCTOU check + backup, then stage the intended new
                     contents under workspace/muse-surgeon/staging/<stamp>/
                     without touching any target. The agent then applies the
                     change with the file-editing tool.
  --verify-external --stage-dir DIR
                     Commit stage: every staged target must now match its
                     staged expected SHA-256 byte for byte. On any mismatch,
                     exit 2 and change nothing (no claims, no state). On a
                     full match, install claims_file (if any), apply the
                     staged appends, read back, and update state.json.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import load_state, save_state, now_jst, runtime_dir, emit


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve(root, p):
    return p if os.path.isabs(p) else os.path.join(root, p)


def check_toctou(root, targets, expected):
    mismatched = []
    for p in targets:
        exp = None
        for k, v in expected.items():
            if resolve(root, k) == p:
                exp = v
                break
        if exp is None:
            mismatched.append({"path": p, "reason": "no expected hash supplied"})
        elif not os.path.exists(p):
            mismatched.append({"path": p, "reason": "target missing"})
        elif sha256_file(p) != exp:
            mismatched.append({"path": p, "reason": "hash mismatch"})
    return mismatched


def compute_intended(files, appends):
    intended = {}
    for p, tmp in files.items():
        with open(tmp, "rb") as f:
            intended[p] = f.read()
    for p, text in appends.items():
        base = intended[p] if p in intended else (
            open(p, "rb").read() if os.path.exists(p) else b"")
        add = text.encode("utf-8")
        if base and not base.endswith(b"\n"):
            add = b"\n" + add
        intended[p] = base + add
    return intended


def make_backup(root, targets):
    stamp = now_jst().strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(runtime_dir(root), "backups", stamp)
    os.makedirs(bdir, exist_ok=True)
    for p in targets:
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(bdir, p.replace("/", "__")))
    return bdir


def do_stage(root, targets, files, appends, manifest, intended):
    """Stage intended contents for the external-edit flow. Writes only
    under workspace/muse-surgeon/staging/; targets are never touched."""
    stamp = now_jst().strftime("%Y%m%d-%H%M%S")
    sdir = os.path.join(runtime_dir(root), "staging", stamp)
    os.makedirs(sdir, exist_ok=True)
    staged = {}
    for i, (p, data) in enumerate(sorted(intended.items())):
        name = f"expected_{i}.bin"
        with open(os.path.join(sdir, name), "wb") as f:
            f.write(data)
        staged[p] = {"expected_sha256": sha256_bytes(data), "staged_file": name,
                     "kind": "file" if p in files else "append_result"}
    stage = {"created_at": now_jst().isoformat(), "summary": manifest.get("summary", ""),
             "targets": staged,
             "appends": {p: t for p, t in appends.items() if p not in files},
             "claims_file": manifest.get("claims_file")}
    with open(os.path.join(sdir, "stage.json"), "w", encoding="utf-8") as f:
        json.dump(stage, f, ensure_ascii=False, indent=2)
    emit({"status": "staged", "stage_dir": sdir,
          "targets": {p: v["expected_sha256"] for p, v in staged.items()},
          "note": "Apply the change with the file-editing tool, then run "
                  "--verify-external --stage-dir <stage_dir> to commit."})
    return 0


def do_verify_external(root, stage_dir):
    with open(os.path.join(stage_dir, "stage.json"), encoding="utf-8") as f:
        stage = json.load(f)
    # 1. Byte-exact verification of every staged file target.
    mismatched = []
    for p, info in stage["targets"].items():
        if info["kind"] != "file":
            continue
        if not os.path.exists(p):
            mismatched.append({"path": p, "reason": "target missing"})
        elif sha256_file(p) != info["expected_sha256"]:
            mismatched.append({"path": p, "reason": "content differs from staged expectation"})
    if mismatched:
        emit({"status": "aborted_external_mismatch", "mismatched": mismatched,
              "note": "Nothing was changed: no claims installed, no appends, no state update."})
        return 2
    # 2. Install claims file if staged.
    installed_claims = None
    claims_src = stage.get("claims_file")
    if claims_src:
        claims_src = resolve(root, claims_src)
        dest = os.path.join(runtime_dir(root), "claims.jsonl")
        with open(claims_src, "rb") as f:
            data = f.read()
        with open(dest, "wb") as f:
            f.write(data)
        with open(dest, "rb") as f:
            if f.read() != data:
                emit({"status": "readback_failed", "failed": [dest]})
                return 3
        installed_claims = sum(1 for ln in data.decode("utf-8").splitlines() if ln.strip())
    # 3. Apply staged appends (e.g. Stream daily-note tail) with read-back.
    for p, text in (stage.get("appends") or {}).items():
        p = resolve(root, p)
        base = open(p, "rb").read() if os.path.exists(p) else b""
        add = text.encode("utf-8")
        if base and not base.endswith(b"\n"):
            add = b"\n" + add
        with open(p, "wb") as f:
            f.write(base + add)
        with open(p, "rb") as f:
            if f.read() != base + add:
                emit({"status": "readback_failed", "failed": [p]})
                return 3
    # 4. State update.
    state = load_state(root)
    state["last_surgery_at"] = now_jst().isoformat()
    state.setdefault("history", []).append(
        {"at": state["last_surgery_at"], "summary": stage.get("summary", ""),
         "mode": "external_edit_verified", "stage_dir": stage_dir,
         "installed_claims": installed_claims})
    save_state(root, state)
    emit({"status": "committed_external", "stage_dir": stage_dir,
          "verified_targets": [p for p, v in stage["targets"].items() if v["kind"] == "file"],
          "installed_claims": installed_claims, "readback_rate": 1.0})
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--expected-hashes", required=False)
    ap.add_argument("--patch-manifest", required=False)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stage", action="store_true")
    ap.add_argument("--verify-external", action="store_true")
    ap.add_argument("--stage-dir", default=None)
    args = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(args.root)) if args.root else os.path.expanduser("~")

    if args.verify_external:
        if not args.stage_dir:
            emit({"status": "error", "reason": "--verify-external requires --stage-dir"})
            return 2
        return do_verify_external(root, args.stage_dir)
    if not args.expected_hashes or not args.patch_manifest:
        emit({"status": "error", "reason": "--expected-hashes and --patch-manifest are required"})
        return 2

    with open(args.expected_hashes, encoding="utf-8") as f:
        expected = json.load(f)
    with open(args.patch_manifest, encoding="utf-8") as f:
        manifest = json.load(f)
    files = {resolve(root, k): v for k, v in (manifest.get("files") or {}).items()}
    appends = {resolve(root, k): v for k, v in (manifest.get("appends") or {}).items()}
    targets = list(files.keys()) + [p for p in appends.keys() if p not in files]

    # 1. TOCTOU check
    mismatched = check_toctou(root, targets, expected)
    if mismatched:
        emit({"status": "aborted_toctou", "mismatched": mismatched})
        return 2

    # intended contents
    intended = compute_intended(files, appends)

    diff = {}
    for p, data in intended.items():
        before = open(p, "rb").read() if os.path.exists(p) else b""
        diff[p] = {"before_chars": len(before.decode("utf-8", "replace")),
                   "after_chars": len(data.decode("utf-8", "replace")),
                   "before_approx_tokens": round(len(before) / 2),
                   "after_approx_tokens": round(len(data) / 2)}

    if args.dry_run:
        emit({"status": "dry_run_ok", "diff": diff})
        return 0

    # 2. Backup
    bdir = make_backup(root, targets)

    if args.stage:
        return do_stage(root, targets, files, appends, manifest, intended)

    # 3. Apply
    for p, data in intended.items():
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)

    # 4. Read-back verification
    failed = []
    for p, data in intended.items():
        with open(p, "rb") as f:
            if f.read() != data:
                failed.append(p)
    if failed:
        emit({"status": "readback_failed", "failed": failed, "backup_dir": bdir,
              "note": "restore from backup_dir before reporting anything"})
        return 3

    # 5. State update
    state = load_state(root)
    state["last_surgery_at"] = now_jst().isoformat()
    state.setdefault("history", []).append(
        {"at": state["last_surgery_at"], "summary": manifest.get("summary", ""),
         "backup_dir": bdir,
         "tokens_before": sum(d["before_approx_tokens"] for d in diff.values()),
         "tokens_after": sum(d["after_approx_tokens"] for d in diff.values())})
    save_state(root, state)
    emit({"status": "applied", "backup_dir": bdir, "diff": diff,
          "readback_rate": 1.0})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
