import csv
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "pythonw.exe"
LOG = ROOT / "logs" / "startup_catchup.log"

# (task_name, script, label, scheduled HH:MM IST)
# NOTE: Evening slot included — its task's StartWhenAvailable never actually
#       fires at boot (verified: missed 14-18 Oct 2026), so catch it here.
#       should_catch_up() skips it when the scheduled task already ran today.
SLOTS = [
    ("AnimeNewsDaily_BestReelCheck", "run_best_reel_check.py", "bestreel", "10:00", []),
    ("AnimeNewsDailyBatch_evening", "run_daily_batch.py", "evening", "17:00", ["evening"]),
    ("AnimeNewsDailyGaming", "run_night_gaming.py", "gaming", "22:00", []),
]

_LOCK = ROOT / "logs" / "startup_catchup.lock"


def _acquire_lock() -> bool:
    try:
        LOG.parent.mkdir(exist_ok=True)
        if _LOCK.exists():
            try:
                old = int(_LOCK.read_text().strip())
                try:
                    import signal

                    os.kill(old, 0)
                    log(f"Another catch-up already running (pid {old})")
                    return False
                except (ProcessLookupError, PermissionError, OSError, ValueError):
                    pass
            except Exception:
                pass
        _LOCK.write_text(str(os.getpid()))
        return True
    except Exception:
        return False


def _release_lock() -> None:
    try:
        if _LOCK.exists() and _LOCK.read_text().strip() == str(os.getpid()):
            _LOCK.unlink(missing_ok=True)
    except Exception:
        pass


def log(msg: str) -> None:
    line = f"[{datetime.now(IST).isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def wait_for_network(max_wait_s: int = 300) -> bool:
    targets = [("8.8.8.8", 53), ("1.1.1.1", 53), ("172.217.166.78", 443)]
    waited = 0
    while waited < max_wait_s:
        for host, port in targets:
            try:
                with socket.create_connection((host, port), timeout=3):
                    log(f"Network up (reachable {host}:{port}) after {waited}s")
                    return True
            except OSError:
                continue
        time.sleep(5)
        waited += 5
    log(f"Network NOT reachable after {max_wait_s}s")
    return False


def task_state(task_name: str) -> dict | None:
    try:
        out = subprocess.run(
            ["schtasks", "/query", "/fo", "csv", "/v", "/tn", task_name],
            capture_output=True, text=True, timeout=30,
        ).stdout
        reader = csv.DictReader(StringIO(out))
        row = next(iter(reader), None)
        if row is None:
            return None
        return {
            "last_run": row.get("Last Run Time", "").strip(),
            "result": row.get("Last Result", "").strip(),
            "next_run": row.get("Next Run Time", "").strip(),
            "status": row.get("Status", "").strip(),
        }
    except Exception as exc:
        log(f"schtasks query failed for {task_name}: {exc}")
        return None


def parse_dt(s: str) -> datetime | None:
    s = s.strip().strip('"')
    if not s or "N/A" in s:
        return None
    for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=IST)
        except ValueError:
            continue
    return None


def should_catch_up(task: dict, slot_time: str) -> bool:
    now = datetime.now(IST)
    last = parse_dt(task.get("last_run", ""))
    result = task.get("result", "")
    if last is not None and last.date() == now.date() and result == "0":
        log(f"    already ran today (result 0) at {last}  -> skip")
        return False
    hh, mm = map(int, slot_time.split(":"))
    if last is None:
        log(f"    no previous run recorded -> catch up")
        return True
    # The most recent HH:MM boundary that has already passed (today if we're
    # past the slot time, otherwise yesterday's).
    boundary_date = now.date() if now.time() >= time_from(hh, mm) else now.date() - timedelta(days=1)
    boundary = datetime.combine(boundary_date, time_from(hh, mm), tzinfo=IST)
    if last >= boundary:
        log(f"    most recent slot ({boundary:%d-%m %H:%M}) already ran or upcoming -> skip")
        return False
    log(f"    PREVIOUS slot missed! last run {last} (< boundary {boundary:%d-%m %H:%M})")
    return True


def time_from(h: int, m: int):
    from datetime import time as _time
    return _time(h, m)


def run_script(script: str, extra: list[str]) -> bool:
    cmd = [str(PYTHON), str(ROOT / "scripts" / script), *extra]
    log(f"  launching: {' '.join(cmd[-3:])}")
    try:
        with open(LOG, "ab") as logf:
            proc = subprocess.Popen(
                cmd,
                stdout=logf, stderr=subprocess.STDOUT,
                cwd=str(ROOT), creationflags=0x00000008,
            )
        log(f"  started pid={proc.pid}")
        return True
    except Exception as exc:
        log(f"  FAILED to launch: {exc}")
        return False


def main() -> int:
    log("=" * 60)
    log("Startup catch-up began")
    if not _acquire_lock():
        return 0
    try:
        if not wait_for_network():
            log("Aborting: no network")
            return 1
        launched = []
        for task_name, script, label, slot_time, extra in SLOTS:
            log(f"Checking {task_name} ({label} @ {slot_time})")
            state = task_state(task_name)
            if state is None:
                log(f"  task not found -> running {label} directly")
                if run_script(script, extra):
                    launched.append(label)
                continue
            if should_catch_up(state, slot_time):
                if run_script(script, extra):
                    launched.append(label)
        if not launched:
            log("Nothing to catch up — all daily slots accounted for")
        else:
            log(f"Launched catch-up: {', '.join(launched)}")
        log("Startup catch-up complete")
        return 0
    finally:
        _release_lock()


if __name__ == "__main__":
    raise SystemExit(main())