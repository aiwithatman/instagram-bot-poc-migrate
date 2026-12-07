"""Upload images to a public host so Meta can fetch them."""

from __future__ import annotations

import base64

import requests


def upload_to_0x0(image_bytes: bytes, *, name: str = "anime-news.jpg") -> str:
    """Upload an image to 0x0.st.

    Args:
        image_bytes: Image data.
        name: Filename.

    Returns:
        Public URL.
    """
    response = requests.post(
        "https://0x0.st",
        files={"file": (name, image_bytes, "image/jpeg")},
        timeout=60,
    )
    response.raise_for_status()
    url = response.text.strip()
    if not url.startswith("https://"):
        raise RuntimeError(f"0x0.st upload failed: {url[:200]}")
    return url


def upload_public(image_bytes: bytes, *, imgbb_api_key: str = "", name: str = "anime-news") -> str:
    """Upload an image to a public host (ImgBB with fallback to 0x0.st).

    Args:
        image_bytes: Image data.
        imgbb_api_key: ImgBB API key.
        name: Filename stem.

    Returns:
        Public URL.
    """
    if imgbb_api_key:
        return upload_to_imgbb(image_bytes, api_key=imgbb_api_key, name=name)

    errors: list[str] = []
    for upload_fn in (upload_to_0x0,):
        try:
            return upload_fn(image_bytes, name=f"{name}.jpg")
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError(
        "No IMGBB_API_KEY and fallback upload failed. "
        f"Add IMGBB_API_KEY to .env. Errors: {' | '.join(errors)}"
    )


def upload_to_imgbb(image_bytes: bytes, *, api_key: str, name: str = "anime-news") -> str:
    """Upload an image to ImgBB.

    Args:
        image_bytes: Image data.
        api_key: ImgBB API key.
        name: Filename stem.

    Returns:
        Public URL.
    """
    response = requests.post(
        "https://api.imgbb.com/1/upload",
        data={
            "key": api_key,
            "image": base64.b64encode(image_bytes).decode("ascii"),
            "name": name,
        },
        timeout=60,
        verify=False,  # corporate SSL proxies may intercept other hosts
    )
    payload = response.json()
    if not response.ok or not payload.get("success"):
        raise RuntimeError(f"imgbb upload failed: {payload}")

    url = payload.get("data", {}).get("url")
    if not url:
        raise RuntimeError("imgbb upload succeeded but no URL returned")
    return url
