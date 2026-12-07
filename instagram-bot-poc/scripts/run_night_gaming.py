"""Run the gaming batch nightly with random delay (0–120 min).

Called by Task Scheduler each night.  The delay varies so the
exact publish time moves around within the night window.

Usage:
    .\.venv\Scripts\python.exe scripts\run_night_gaming.py          # live
    .\.venv\Scripts\python.exe scripts\run_night_gaming.py --dry    # dry-run (no publish)
"""
from __future__ import annotations

import logging
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

NIGHT_DELAY_MAX = 120  # max random delay in minutes


def main() -> int:
    dry = "--dry" in sys.argv

    delay_s = random.randint(0, NIGHT_DELAY_MAX * 60)
    if delay_s > 10:
        print(f"  Random delay: {delay_s // 60}m {delay_s % 60}s (window: up to {NIGHT_DELAY_MAX}m)")
        time.sleep(delay_s)

    print(f"\n{'='*60}")
    print("  NIGHT GAMING BATCH")
    print(f"{'='*60}\n")

    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    script = str(ROOT / "scripts" / "run_gaming_batch.py")
    cmd = [python, script]
    if not dry:
        cmd.append("--publish")

    print(f"  Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"  NIGHT GAMING BATCH FAILED (exit={result.returncode})")
        return result.returncode

    print(f"\n{'='*60}")
    print("  NIGHT GAMING BATCH COMPLETE")
    print(f"{'='*60}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
