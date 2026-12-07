"""Run best reel check, save output, and notify."""
import subprocess, sys, os
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))

python = str(ROOT / ".venv" / "Scripts" / "python.exe")
check_script = str(ROOT / "scripts" / "check_best_reel.py")
log_path = ROOT / "output" / "best_reel_check_log.txt"

result = subprocess.run([python, check_script], capture_output=True, text=True)
timestamp = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
output = f"=== BEST REEL CHECK @ {timestamp} ===\n{result.stdout}\n{result.stderr}\n"

with open(log_path, "w", encoding="utf-8") as f:
    f.write(output)

print(output)

# Desktop notification
try:
    subprocess.run(["powershell", "-Command", "msg * \"Best Reel Check - check performance\""], capture_output=True, timeout=5)
except Exception:
    pass
