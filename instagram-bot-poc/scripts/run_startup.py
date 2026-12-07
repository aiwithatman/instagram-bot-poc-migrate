"""Run missed batch slots at startup/logon.
Checks batch_log.json for today's runs and catches up on any missed slots.

Usage:
    python scripts/run_startup.py
    python scripts/run_startup.py --dry-run
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))

BATCH_LOG = ROOT / "output" / "batch_log.json"

ALL_SLOTS = ["morning", "afternoon", "evening", "late"]


def _get_today_slots() -> set[str]:
    """Return set of slot names that have already run today (IST)."""
    today_str = datetime.now(IST).strftime("%Y-%m-%d")
    done: set[str] = set()
    if not BATCH_LOG.is_file():
        return done
    try:
        entries = json.loads(BATCH_LOG.read_text(encoding="utf-8"))
        for entry in entries:
            planned = entry.get("planned_at", "")
            slot = entry.get("slot", "")
            if planned.startswith(today_str) and slot in ALL_SLOTS:
                done.add(slot)
    except Exception:
        pass
    return done


def _run_slot(slot: str, dry_run: bool = False) -> bool:
    python = ROOT / ".venv" / "Scripts" / "python.exe"
    script = ROOT / "scripts" / "run_daily_batch.py"
    cmd = [str(python), str(script), slot]
    print(f"\n{'='*60}")
    print(f"  STARTUP CATCHUP — {slot}")
    print(f"{'='*60}")
    if dry_run:
        cmd.append("--dry-run")
        print(f"  Would run: {' '.join(cmd)}")
        return True
    try:
        result = subprocess.run(cmd, timeout=7200)
        return result.returncode == 0
    except Exception as exc:
        print(f"  [ERROR] {slot} failed: {exc}")
        return False


def _run_best_reel_check() -> None:
    """Run best reel performance check and print results."""
    check_script = ROOT / "scripts" / "run_best_reel_check.py"
    if not check_script.exists():
        return
    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    try:
        import subprocess
        result = subprocess.run([python, str(check_script)], capture_output=True, text=True, timeout=30)
        output = (result.stdout + result.stderr).strip()
        if output:
            # Show key metrics only
            for line in output.splitlines():
                if any(m in line for m in ("views", "likes", "reach", "saved", "shares", "PASS", "FAIL", "Metric", "Result", "Target", "BEST REEL")):
                    print(f"  {line}")
    except Exception as exc:
        print(f"  [BEST REEL CHECK] skipped: {exc}")


def main() -> int:
    print(f"\n{'='*60}")
    print(f"  STARTUP CATCHUP — {datetime.now(IST).strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*60}")
    _run_best_reel_check()
    dry_run = "--dry-run" in sys.argv

    today_slots = _get_today_slots()
    missed = [s for s in ALL_SLOTS if s not in today_slots]

    print(f"Startup catchup — {datetime.now(IST).strftime('%Y-%m-%d %H:%M IST')}")
    print(f"  Already ran: {', '.join(today_slots) if today_slots else 'none'}")
    print(f"  Missed:      {', '.join(missed) if missed else 'none'}")
    print(f"  Dry run:     {dry_run}")
    print()

    if not missed:
        print("All slots already ran today. Nothing to do.")
        return 0

    # Run only overdue slots that should have fired by now
    current_hour = datetime.now(IST).hour
    SLOT_DEADLINES = {"morning": 8, "afternoon": 12, "evening": 17, "late": 21}
    due = [s for s in missed if current_hour >= SLOT_DEADLINES.get(s, 99)]

    if not due:
        print(f"No overdue slots (current hour: {current_hour}). Waiting for scheduled times.")
        return 0

    print(f"Overdue slots to catch up: {', '.join(due)}")
    print()

    for slot in due:
        ok = _run_slot(slot, dry_run=dry_run)
        if not ok:
            print(f"  [WARN] {slot} failed, continuing to next slot")
        if slot != due[-1]:
            delay = 300
            print(f"  Waiting {delay}s before next slot...")
            time.sleep(delay)

    print(f"\n[v] Startup catchup complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
