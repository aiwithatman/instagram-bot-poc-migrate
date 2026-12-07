"""Computer vision checks for hero image quality and content type.

Uses OpenCV to reject real-photo stock images (cats, landscapes, food, people)
while passing anime art, card composites, and illustrations.

Algorithm: 4-signal weighted scoring + 1 targeted penalty.

Signals:
  1. Edge density via Canny — anime has line art (15%)
  2. Mean saturation — anime is vibrant (25%)
  3. Dark edge ratio — anime has dark outlines (40%)
  4. Local variance (8x8 blocks) — anime has flat fills (20%)

Penalty:
  - High-contrast landscape with dark silhouettes (mountain, city) (x0.55)

Tested against 10 Unsplash stock photos (0 passed), 3 synthetic story
cards (3 passed), and 4 low-res MAL key visuals (1 passed) as at June 2026.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)

MIN_ANIME_SCORE = 45


def _decode(img_bytes: bytes) -> np.ndarray | None:
    arr = np.frombuffer(img_bytes, np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def anime_score(img_bytes: bytes) -> float:
    """Score 0-100 — how much an image resembles anime art vs real photo.

    Uses four weighted signals plus one landscape penalty.
    """
    img = _decode(img_bytes)
    if img is None:
        return 0.0

    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Signal 1: Edge density via Canny
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.count_nonzero(edges) / (h * w)
    edge_score = min(edge_density * 400, 100)

    # Signal 2: Mean saturation
    mean_sat = float(np.mean(hsv[:, :, 1]))
    sat_score = min(mean_sat / 2.0, 100)

    # Signal 3: Dark edge ratio (line art detector)
    edge_pixels = gray[edges > 0]
    if len(edge_pixels) > 0:
        dark_ratio = np.count_nonzero(edge_pixels < 60) / len(edge_pixels)
    else:
        dark_ratio = 0.0
    dark_score = min(dark_ratio * 200, 100)

    # Signal 4: Local variance (8x8 blocks) — flat fills = anime
    hb, wb = h // 8, w // 8
    if hb > 0 and wb > 0:
        blocks = gray[:hb*8, :wb*8].reshape(hb, 8, wb, 8)
        mean_std = float(blocks.std(axis=(1, 3)).mean())
    else:
        mean_std = 50.0
    var_score = max(100 - mean_std * 2.5, 0)

    score = (
        edge_score * 0.15 +
        sat_score * 0.25 +
        dark_score * 0.40 +
        var_score * 0.20
    )

    # Penalty: high-contrast landscape with dark silhouetted edges (mountain, city)
    if edge_density > 0.12 and 0.20 < dark_ratio < 0.35 and mean_std > 12 and mean_sat > 80:
        score *= 0.55

    return round(min(score, 100), 1)


def is_anime_art(img_bytes: bytes, min_score: int = MIN_ANIME_SCORE) -> bool:
    """Return True if image passes as anime art (not real photo)."""
    score = anime_score(img_bytes)
    passed = score >= min_score
    if not passed:
        logger.info(
            "CV: image rejected as non-anime (score=%.1f, threshold=%d)",
            score, min_score,
        )
    return passed


def enhance_for_card(img_bytes: bytes) -> bytes:
    """Auto-adjust brightness, contrast, and sharpness for card display."""
    img = _decode(img_bytes)
    if img is None:
        return img_bytes

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    l = clahe.apply(l)
    enhanced = cv2.merge([l, a, b])
    enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)

    sharpen_kernel = np.array([
        [0, -0.5, 0],
        [-0.5, 3, -0.5],
        [0, -0.5, 0],
    ])
    sharpened = cv2.filter2D(enhanced, -1, sharpen_kernel)

    hsv = cv2.cvtColor(sharpened, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.1, 0, 255)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.05, 0, 255)
    result = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    _, buf = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 97])
    return buf.tobytes()


def check_card_image(img_bytes: bytes) -> tuple[bool, float, str]:
    """Full check: is it anime art? Returns (pass, score, reason)."""
    score = anime_score(img_bytes)
    if score >= 60:
        return True, score, f"anime art (score={score})"
    if score >= MIN_ANIME_SCORE:
        return True, score, f"borderline (score={score})"
    return False, score, f"rejected as non-anime (score={score})"
