#!/usr/bin/env python3
"""check_due.py — is a memory surgery due? Also surfaces pending derived checks.

Usage:
  python3 check_due.py [--root DIR] [--set-interval N]
Output: JSON {last_surgery_at, interval_days, days_elapsed, is_due,
              pending_derived_checks, overdue_derived_checks}
First run initialises state.json (interval 14, last_surgery_at null, is_due true).
"""
import argparse
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import load_state, save_state, now_jst, parse_time, emit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--set-interval", type=int, default=None)
    args = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(args.root)) if args.root else os.path.expanduser("~")

    state_file = os.path.join(root, "workspace", "muse-surgeon", "state.json")
    first_run = not os.path.exists(state_file)
    state = load_state(root)
    if args.set_interval:
        state["interval_days"] = args.set_interval
    if first_run or args.set_interval:
        save_state(root, state)

    now = now_jst()
    last = parse_time(state.get("last_surgery_at"))
    if last is None:
        days_elapsed, is_due = None, True
    else:
        days_elapsed = (now - last).total_seconds() / 86400.0
        is_due = days_elapsed >= state.get("interval_days", 14)

    pending = state.get("pending_derived_checks", [])
    overdue = []
    for chk in pending:
        dl = parse_time(chk.get("deadline"))
        if dl and now > dl:
            overdue.append(chk)
    emit({"last_surgery_at": state.get("last_surgery_at"),
          "interval_days": state.get("interval_days", 14),
          "days_elapsed": days_elapsed, "is_due": is_due,
          "pending_derived_checks": pending,
          "overdue_derived_checks": overdue})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
