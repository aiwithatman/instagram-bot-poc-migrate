"""QA Workflow — Gemini plans everything, dry-run shows what would post, no publishing.

Run this daily to preview all pipelines before publishing.
No fallbacks — if Gemini fails, the workflow fails.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

# Fix Windows console encoding for emoji/unicode
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

REQUIRED_KEYS = ["main_reel", "card", "scene_pack", "gaming"]


def run_cmd(cmd: list[str], timeout: int = 180) -> tuple[int, str, str]:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"


def show_ai_plan(plan: dict) -> None:
    """Display the AI-generated plan in a readable format."""
    print("\n" + "=" * 60)
    print("  TODAY'S AI CONTENT PLAN (Gemini)")
    print("=" * 60)

    # Division 1: Main Reel (Raw Clips)
    reel = plan.get("main_reel", {})
    print(f"\n  DIVISION 1 (Raw Clips):")
    print(f"    Anime:    {reel.get('anime', '?')}")
    print(f"    Scene:    {reel.get('scene', '?')}")
    print(f"    Search:   {reel.get('youtube_search', '?')}")
    print(f"    Overlay:  {reel.get('text_overlay', '?')}")
    print(f"    Duration: {reel.get('duration_s', 20)}s")
    print(f"    Reason:   {reel.get('reason', '?')}")
    print(f"    Caption:  {reel.get('caption', '?')[:100]}...")

    # Division 2: Card (with Anime OSTs)
    card = plan.get("card", {})
    print(f"\n  DIVISION 2 (Card with OSTs):")
    entries = card.get("entries", []) if isinstance(card, dict) else card if isinstance(card, list) else []
    for i, entry in enumerate(entries, 1):
        if isinstance(entry, dict):
            print(f"    {i}. {entry.get('title', '?')} [{entry.get('category', '?')}]")
            print(f"       {entry.get('update', '?')}")
        else:
            print(f"    {i}. {entry}")

    # Division 3: Scene Pack
    pack = plan.get("scene_pack", {})
    print(f"\n  DIVISION 3 (Scene Pack):")
    print(f"    Anime:    {pack.get('anime', '?')}")
    print(f"    Scene:    {pack.get('scene', '?')}")
    print(f"    Search:   {pack.get('youtube_search', '?')}")
    print(f"    Overlay:  {pack.get('text_overlay', '?')}")
    print(f"    Duration: {pack.get('duration_s', 20)}s")
    print(f"    Caption:  {pack.get('caption', '?')[:100]}...")

    # Division 4: Gaming
    gaming = plan.get("gaming", {})
    print(f"\n  DIVISION 4 (Gaming):")
    card_g = gaming.get("card", {})
    reel_g = gaming.get("reel", {})
    if card_g:
        print(f"    Card: {card_g.get('game', '?')} — {card_g.get('title', '?')}")
        for f in card_g.get("facts", [])[:3]:
            print(f"      - {f}")
    if reel_g:
        print(f"    Reel: {reel_g.get('game', '?')} — {reel_g.get('scene', '?')}")
        print(f"    Search: {reel_g.get('youtube_search', '?')}")

    # Division 5 (Bankai/TTS) — AD-HOC ONLY, not planned by Gemini
    print(f"\n  DIVISION 5 (Bankai/TTS): Ad-hoc only — run publish_tts_reel.py manually")


def main() -> int:
    load_dotenv(ROOT / ".env")

    print("=" * 60)
    print("  QA WORKFLOW — GEMINI PLANS, DRY-RUN PREVIEWS")
    print("  No fallbacks — if Gemini fails, we stop.")
    print("=" * 60)

    # Step 1: Run AI planner
    print("\n[Step 1] Running Gemini AI planner...")
    venv_python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    code, out, err = run_cmd(
        [venv_python, str(ROOT / "scripts" / "plan_daily_ai.py")],
        timeout=180,
    )
    if code != 0:
        print(f"\n  FATAL: AI planner failed (exit code {code})")
        print(f"  stdout: {(out or '')[-500:]}")
        print(f"  stderr: {(err or '')[-500:]}")
        return 1

    # Step 2: Load and validate plan
    plan_path = ROOT / "output" / "ai_daily_plan.json"
    if not plan_path.exists():
        print("\n  FATAL: No plan file generated")
        return 1

    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    missing = [k for k in REQUIRED_KEYS if not plan.get(k)]
    if missing:
        print(f"\n  FATAL: AI plan is missing divisions: {', '.join(missing)}")
        return 1

    # Step 3: Display the plan
    show_ai_plan(plan)

    # Step 4: Dry-run each pipeline to show what would actually be published
    print("\n" + "=" * 60)
    print("  DRY-RUN PREVIEWS (what would actually publish)")
    print("=" * 60)

    # Division 1: Main Reels (Raw Clips)
    print("\n--- Division 1: Raw Clips ---")
    code, out, err = run_cmd(
        [venv_python, str(ROOT / "scripts" / "run_daily_batch.py"), "evening", "--dry-run"],
        timeout=120,
    )
    for line in (out + err).splitlines():
        if any(k in line for k in ["DIVISION", "Would run", "scene(s)", "bankai", "Dry-run"]):
            print(f"  {line.strip()}")

    # Division 3: Scene Pack
    print("\n--- Division 3: Scene Pack ---")
    code, out, err = run_cmd(
        [venv_python, str(ROOT / "scripts" / "publish_scene_pack.py"), "--dry-run"],
        timeout=60,
    )
    for line in (out + err).splitlines():
        if any(k in line for k in ["SCENE PACK", "Anime", "Duration", "Dry run", "Would"]):
            print(f"  {line.strip()}")

    # Summary
    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    print("  Divisions 1-4 planned by Gemini. Division 5 is ad-hoc (manual).")
    print("  To publish, run: python scripts/run_daily_batch.py evening")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
