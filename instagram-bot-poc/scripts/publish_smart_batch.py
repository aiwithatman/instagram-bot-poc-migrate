"""Analytics-driven batch: plan from reach/saves data, then publish with intervals."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.growth.smart_batch import (  # noqa: E402
    build_smart_plan,
    recently_used_keys,
    save_plan,
    print_plan,
)


def _run(cmd: list[str], *, label: str) -> bool:
    print(f"\n{'=' * 60}\n▶ {label}\n   {datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC\n{'=' * 60}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print(f"✗ Failed: {label}")
        return False
    print(f"✓ Done: {label}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Smart analytics-driven publish batch")
    parser.add_argument("--count", type=int, default=6, help="Posts in this batch")
    parser.add_argument("--delay", type=int, default=300, help="Seconds between posts (5 min default)")
    parser.add_argument(
        "--cooldown-hours",
        type=int,
        default=96,
        help="Hard-block same preset if posted within N hours (default 4 days)",
    )
    parser.add_argument(
        "--allow-repeats",
        action="store_true",
        help="Allow repeats only if not enough fresh content (off by default)",
    )
    parser.add_argument("--plan-only", action="store_true", help="Only generate plan JSON, do not publish")
    parser.add_argument("--dry-run", action="store_true", help="Pass --dry-run to each publish script")
    parser.add_argument("--use-saved-plan", action="store_true", help="Run data/smart_batch_plan.json as-is")
    args = parser.parse_args()

    used = recently_used_keys(hours=args.cooldown_hours)

    if args.use_saved_plan:
        plan_path = ROOT / "data" / "smart_batch_plan.json"
        if not plan_path.is_file():
            print(f"No saved plan at {plan_path}. Run without --use-saved-plan first.")
            return 1
        data = json.loads(plan_path.read_text(encoding="utf-8"))
        plan_items = data.get("items", [])
        plan = [(item["label"], item["cmd"]) for item in plan_items]
        print(f"Using saved plan from {data.get('generated_at', '?')}")
    else:
        planned = build_smart_plan(
            count=args.count,
            cooldown_hours=args.cooldown_hours,
            allow_repeats=args.allow_repeats,
        )
        if not planned:
            print(
                f"No fresh content (everything posted in last {args.cooldown_hours}h). "
                "Try --cooldown-hours 48, or add new presets to BATCH_POOL."
            )
            return 1
        print_plan(planned, used=used, cooldown_hours=args.cooldown_hours)
        save_plan(planned)
        print(f"Plan saved → data/smart_batch_plan.json")
        plan = [(p.label, p.cmd) for p in planned]

    if args.plan_only:
        return 0

    dry = ["--dry-run"] if args.dry_run else []
    plan_cmds = [(label, cmd + dry) for label, cmd in plan]

    print(f"\nPublishing {len(plan_cmds)} items | delay={args.delay}s ({args.delay // 60} min)\n")
    ok = 0
    for i, (label, cmd) in enumerate(plan_cmds):
        if _run(cmd, label=label):
            ok += 1
        elif not args.dry_run:
            print("Stopping after failure.")
            break
        if i < len(plan_cmds) - 1:
            if args.dry_run:
                print("(dry-run — skipping wait)")
            else:
                print(f"\n⏳ Waiting {args.delay}s…")
                time.sleep(args.delay)

    print(f"\nSmart batch complete: {ok}/{len(plan_cmds)}")
    return 0 if ok == len(plan_cmds) else 1


if __name__ == "__main__":
    raise SystemExit(main())
