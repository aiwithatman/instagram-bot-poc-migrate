"""Check caption text for potential spoilers (no publish)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.content.spoiler_check import analyze_spoilers, apply_spoiler_label, format_report  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Check text for spoiler risk")
    parser.add_argument("--caption", help="Caption text to check")
    parser.add_argument("--title", default="", help="Optional title/headline")
    parser.add_argument("--file", type=Path, help="Read caption from a text file")
    args = parser.parse_args()

    caption = args.caption or ""
    if args.file:
        caption = args.file.read_text(encoding="utf-8")
    if not caption.strip():
        print("ERROR: provide --caption or --file")
        return 1

    report = analyze_spoilers(caption, title=args.title)
    print(format_report(report))
    if report.has_issues:
        print("\nSuggested caption with labels:")
        print("-" * 40)
        print(apply_spoiler_label(caption, report))
        print("-" * 40)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
