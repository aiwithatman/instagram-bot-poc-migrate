"""Detect potential spoilers in captions before publishing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class SpoilerLevel(str, Enum):
    """Severity level for spoiler risk."""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class SpoilerReport:
    """Result of a spoiler analysis."""

    level: SpoilerLevel
    score: int
    reasons: list[str] = field(default_factory=list)

    @property
    def has_issues(self) -> bool:
        return self.level != SpoilerLevel.NONE

    @property
    def blocks_publish(self) -> bool:
        return self.level == SpoilerLevel.HIGH


# (pattern, points, human-readable reason)
_PATTERNS: list[tuple[str, int, str]] = [
    (r"\b(spoiler|spoilers|spoiler alert)\b", 2, "Contains explicit spoiler wording"),
    (r"\b(dies|died|killed|death of|passes away|is dead|was killed|gets killed)\b", 4, "Mentions character death"),
    (r"\b(ending revealed|plot leak|leaked ending|ending leaks)\b", 5, "References leaked/revealed ending"),
    (r"\b(who dies|who killed|who dies in)\b", 4, "Death-related question may spoil"),
    (r"\b(final episode|series finale|last episode).{0,40}(death|dies|killed|reveals)\b", 5, "Finale + reveal language"),
    (r"\b(chapter \d+|episode \d+).{0,30}(death|dies|killed|reveals?|twist)\b", 4, "Specific chapter/episode reveal"),
    (r"\b(turns out to be|revealed to be|actually the|secret identity)\b", 3, "Identity/plot twist language"),
    (r"\b(betrayal|traitor|dies at the end)\b", 3, "Major plot twist keywords"),
    (r"\b(manga ending|anime ending).{0,25}(reveals?|confirms?)\b", 4, "Ending confirmation"),
]


def analyze_spoilers(text: str, *, title: str = "") -> SpoilerReport:
    """Score combined title + caption for spoiler risk."""
    combined = f"{title}\n{text}".lower()
    score = 0
    reasons: list[str] = []

    for pattern, points, reason in _PATTERNS:
        if re.search(pattern, combined, re.IGNORECASE | re.DOTALL):
            score += points
            if reason not in reasons:
                reasons.append(reason)

    if score >= 8:
        level = SpoilerLevel.HIGH
    elif score >= 5:
        level = SpoilerLevel.MEDIUM
    elif score >= 2:
        level = SpoilerLevel.LOW
    else:
        level = SpoilerLevel.NONE

    return SpoilerReport(level=level, score=score, reasons=reasons)


def apply_spoiler_label(caption: str, report: SpoilerReport) -> str:
    """Add spoiler prefix/tags when medium+ risk and not already labeled."""
    if report.level in {SpoilerLevel.NONE, SpoilerLevel.LOW}:
        return caption
    if "⚠️" in caption or "#spoiler" in caption.lower():
        return caption
    prefix = "⚠️ SPOILERS\n\n" if report.level == SpoilerLevel.HIGH else "⚠️ Possible spoilers\n\n"
    suffix = "" if "#spoiler" in caption.lower() else "\n\n#spoiler #animespoilers"
    return prefix + caption.rstrip() + suffix


def format_report(report: SpoilerReport) -> str:
    """Format a spoiler report as a human-readable string.

    Args:
        report: The spoiler report.

    Returns:
        Formatted string.
    """
    if not report.has_issues:
        return "Spoiler check: OK (no issues detected)"
    lines = [f"Spoiler check: {report.level.value.upper()} (score {report.score})"]
    for reason in report.reasons:
        lines.append(f"  • {reason}")
    return "\n".join(lines)
