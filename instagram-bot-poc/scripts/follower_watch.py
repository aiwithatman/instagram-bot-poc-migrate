"""Track follower count and alert on drops.

Shows a Windows popup + writes to alert log when followers decrease.

Usage:
    .\.venv\Scripts\python.exe scripts\follower_watch.py           # check and alert
    .\.venv\Scripts\python.exe scripts\follower_watch.py --init    # store baseline
    .\.venv\Scripts\python.exe scripts\follower_watch.py --force   # alert even no change
Scheduled daily to detect unfollows.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from src.config import Settings  # noqa: E402

SNAPSHOT_PATH = ROOT / "data" / "follower_snapshot.json"
ALERT_LOG = ROOT / "data" / "follower_alerts.log"


def _fetch_count() -> int:
    import requests
    s = Settings.from_env()
    url = (
        f"https://graph.facebook.com/{s.graph_api_version}/{s.ig_user_id}"
        f"?fields=followers_count&access_token={s.meta_access_token}"
    )
    resp = requests.get(url).json()
    return resp.get("followers_count", 0)


def _load_snapshot() -> dict | None:
    if SNAPSHOT_PATH.exists():
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    return None


def _save_snapshot(count: int) -> None:
    data = {
        "followers_count": count,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    SNAPSHOT_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _show_popup(title: str, body: str) -> None:
    """Show a Windows toast/balloon notification.
    
    Falls back to msg * if the Wscript popup fails.
    """
    try:
        ps_script = (
            f'Add-Type -AssemblyName System.Windows.Forms; '
            f'$notify = New-Object System.Windows.Forms.NotifyIcon; '
            f'$notify.Icon = [System.Drawing.SystemIcons]::Information; '
            f'$notify.BalloonTipTitle = "{title}"; '
            f'$notify.BalloonTipText = "{body}"; '
            f'$notify.BalloonTipIcon = "Warning"; '
            f'$notify.Visible = $true; '
            f'$notify.ShowBalloonTip(10000); '
            f'Start-Sleep 12; '
            f'$notify.Dispose()'
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            timeout=20, capture_output=True,
        )
    except Exception:
        try:
            subprocess.run(["msg", "*", f"{title}: {body}"], timeout=10, capture_output=True)
        except Exception:
            pass


def _log_alert(line: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    entry = f"[{ts}] {line}"
    with ALERT_LOG.open("a", encoding="utf-8") as f:
        f.write(entry + "\n")
    print(f"  [LOG] {entry}")


def main() -> int:
    current = _fetch_count()
    print(f"Current followers: {current}")

    snapshot = _load_snapshot()

    if "--init" in sys.argv:
        _save_snapshot(current)
        print(f"Baseline saved: {current} followers")
        return 0

    if snapshot is None:
        _save_snapshot(current)
        print(f"No prior snapshot — saved baseline: {current}")
        return 0

    previous = snapshot.get("followers_count", current)
    diff = current - previous

    if diff < 0:
        lost = abs(diff)
        msg = f"FOLLOWER LOST! {lost} unfollow{'er' if lost == 1 else 'ers'} (was {previous}, now {current})"
        print(f"\n⚠️  {msg}")
        print(f"   (cannot identify who — API does not expose follower list)")
        _log_alert(msg)
        _show_popup("Instagram Bot Alert", msg)
    elif diff > 0:
        print(f"  Gained {diff} follower(s)! ({previous} \u2192 {current})")
    else:
        print("  No change.")

    _save_snapshot(current)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
