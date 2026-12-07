"""Analyze Instagram posts before or after publishing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from PIL import Image

from src.content.anilist import fetch_anime_art, series_from_text
from src.content.spoiler_check import analyze_spoilers, format_report


@dataclass
class PostAnalysis:
    """Result of analyzing a post draft or published entry."""

    title: str
    overall: int  # 0–100
    caption_score: int
    image_score: int
    relevance_score: int
    grade: str
    issues: list[str] = field(default_factory=list)
    tips: list[str] = field(default_factory=list)
    hero_source: str = "unknown"
    hero_series: str = ""
    spoiler_report: str = ""
    caption_length: int = 0
    hashtag_count: int = 0


def _grade(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def _analyze_caption(caption: str, title: str) -> tuple[int, list[str], list[str], int, int]:
    issues: list[str] = []
    tips: list[str] = []
    score = 70
    length = len(caption)
    hashtags = len(re.findall(r"#\w+", caption))

    if length < 80:
        score -= 15
        issues.append("Caption too short — add hook + context")
    elif length > 2100:
        score -= 20
        issues.append("Caption near Instagram 2200 char limit")
    else:
        score += 5

    if hashtags < 5:
        score -= 10
        tips.append("Add 5–12 hashtags (#anime #animenews #onepiece etc.)")
    elif hashtags > 20:
        score -= 5
        issues.append("Too many hashtags — looks spammy")
    else:
        score += 5

    if not re.search(r"[?👇🔥💬]", caption):
        score -= 8
        tips.append("Add engagement hook (question, 👇, or call to comment)")
    else:
        score += 5

    if "http" in caption.lower():
        score -= 3
        tips.append("'Link in bio' often beats raw URLs on Instagram")

    spoiler = analyze_spoilers(caption, title=title)
    if spoiler.level.value == "high":
        score -= 25
        issues.append("High spoiler risk — add ⚠️ SPOILERS or soften wording")
    elif spoiler.level.value == "medium":
        score -= 5
        tips.append("Spoiler label recommended")

    return max(0, min(100, score)), issues, tips, length, hashtags


def _analyze_image(image_bytes: bytes | None, image_path: Path | None) -> tuple[int, list[str], list[str], str]:
    issues: list[str] = []
    tips: list[str] = []
    score = 50
    source = "none"

    data = image_bytes
    if data is None and image_path and image_path.exists():
        data = image_path.read_bytes()
        source = "local_file"

    if not data:
        issues.append("No image — hero slot will show placeholder")
        return 20, issues, tips, source

    try:
        img = Image.open(BytesIO(data))
        w, h = img.size
        if w >= 1080 and h >= 1080:
            score += 25
        elif w >= 800:
            score += 10
        else:
            score -= 15
            issues.append(f"Low resolution ({w}×{h}) — aim for 1080×1080")
        if abs(w - h) > 100:
            tips.append("Square 1:1 crops best on Instagram feed")
        score += 10  # has image
    except Exception:
        issues.append("Could not read image file")
        return 30, issues, tips, source

    return max(0, min(100, score)), issues, tips, source


def _analyze_relevance(title: str, hero_source: str, hero_label: str) -> tuple[int, list[str], list[str], str]:
    issues: list[str] = []
    tips: list[str] = []
    score = 50
    series = series_from_text(title) or series_from_text(hero_label) or ""

    if hero_source == "anilist":
        score += 40
        tips.append(f"Hero uses official {hero_label} artwork from AniList ✓")
    elif hero_source == "local":
        score += 30
    elif hero_source in {"pexels", "pixabay"}:
        score += 10
        if series:
            issues.append(f"Generic stock photo — use AniList art for «{series}» instead")
            tips.append(f"Re-run with AniList match or --hero-image for {series}")
        else:
            tips.append("No anime detected in title — stock may be off-topic")
    elif hero_source == "none":
        score -= 20
        issues.append("No hero image — post will look empty")

    if series and hero_source != "anilist":
        try:
            art = fetch_anime_art(series)
            if art:
                tips.append(f"AniList has art for «{art.title}» — will auto-use on next publish")
        except Exception:
            pass

    return max(0, min(100, score)), issues, tips, series


def analyze_post(
    *,
    title: str,
    caption: str,
    image_bytes: bytes | None = None,
    image_path: Path | None = None,
    hero_source: str = "unknown",
    hero_label: str = "",
) -> PostAnalysis:
    """Score a post draft or published entry."""
    cap_score, cap_issues, cap_tips, cap_len, tags = _analyze_caption(caption, title)
    img_score, img_issues, img_tips, detected_src = _analyze_image(image_bytes, image_path)
    src = hero_source if hero_source != "unknown" else detected_src
    rel_score, rel_issues, rel_tips, series = _analyze_relevance(title, src, hero_label or title)

    all_issues = cap_issues + img_issues + rel_issues
    all_tips = list(dict.fromkeys(cap_tips + img_tips + rel_tips))

    overall = int(cap_score * 0.35 + img_score * 0.25 + rel_score * 0.40)
    spoiler = analyze_spoilers(caption, title=title)

    return PostAnalysis(
        title=title,
        overall=overall,
        caption_score=cap_score,
        image_score=img_score,
        relevance_score=rel_score,
        grade=_grade(overall),
        issues=all_issues,
        tips=all_tips,
        hero_source=src,
        hero_series=series,
        spoiler_report=format_report(spoiler),
        caption_length=cap_len,
        hashtag_count=tags,
    )


def format_analysis(report: PostAnalysis) -> str:
    """Format a PostAnalysis as a human-readable string.

    Args:
        report: The analysis result.

    Returns:
        Formatted string.
    """
    lines = [
        f"Post analysis — grade {report.grade} ({report.overall}/100)",
        f"Title: {report.title[:70]}{'…' if len(report.title) > 70 else ''}",
        "",
        f"  Caption:    {report.caption_score}/100  ({report.caption_length} chars, {report.hashtag_count} hashtags)",
        f"  Image:      {report.image_score}/100",
        f"  Relevance:  {report.relevance_score}/100  (hero: {report.hero_source}, series: {report.hero_series or '—'})",
        "",
        report.spoiler_report,
    ]
    if report.issues:
        lines.append("\nIssues:")
        for issue in report.issues:
            lines.append(f"  • {issue}")
    if report.tips:
        lines.append("\nTips:")
        for tip in report.tips:
            lines.append(f"  • {tip}")
    return "\n".join(lines)
