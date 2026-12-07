"""Instagram Graph API client for content publishing."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import requests

logger = logging.getLogger(__name__)


class InstagramAPIError(Exception):
    """Raised when the Graph API returns an error response."""

    def __init__(self, message: str, *, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


@dataclass(frozen=True)
class PublishResult:
    """Result of a successful publish operation."""
    container_id: str
    media_id: str


@dataclass(frozen=True)
class MediaItem:
    """A single Instagram media item from the profile."""
    media_id: str
    caption: str
    timestamp: str
    media_type: str


class InstagramPublisher:
    """Two-step publish: create container → poll → media_publish."""

    def __init__(
        self,
        *,
        access_token: str,
        ig_user_id: str,
        api_version: str = "v22.0",
        base_url: str | None = None,
        session: requests.Session | None = None,
    ):
        """Initialize the publisher with authentication and API configuration.

        Args:
            access_token: Instagram or Facebook access token.
            ig_user_id: Instagram user ID.
            api_version: Graph API version.
            base_url: Base URL override (auto-detected from token prefix).
            session: Requests session for connection reuse.
        """
        self.access_token = access_token
        self.ig_user_id = ig_user_id
        self.api_version = api_version
        # Instagram Login tokens (IGA...) use graph.instagram.com; Facebook Login (EAA...) use graph.facebook.com
        if base_url is None:
            base_url = (
                "https://graph.instagram.com"
                if access_token.startswith("IGA")
                else "https://graph.facebook.com"
            )
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{self.api_version}/{path.lstrip('/')}"

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = dict(params or {})
        params["access_token"] = self.access_token

        response = self.session.request(
            method,
            self._url(path),
            params=params,
            data=data,
            timeout=60,
        )

        try:
            payload = response.json()
        except ValueError as exc:
            raise InstagramAPIError(
                f"Non-JSON response ({response.status_code}): {response.text[:500]}",
                status_code=response.status_code,
            ) from exc

        if not response.ok or "error" in payload:
            error = payload.get("error", {})
            message = error.get("message", response.text)
            raise InstagramAPIError(
                message,
                status_code=response.status_code,
                payload=payload,
            )

        return payload

    def create_media_container(
        self,
        *,
        caption: str,
        image_url: str | None = None,
        video_url: str | None = None,
        media_type: str = "IMAGE",
        is_carousel_item: bool = False,
        audio_configuration: dict | None = None,
    ) -> str:
        """Create a media container on Instagram.

        Args:
            caption: Post caption.
            image_url: Public URL of the image.
            video_url: Public URL of the video.
            media_type: IMAGE, VIDEO, REELS, or STORIES.
            is_carousel_item: Whether this is a carousel child.
            audio_configuration: Audio config for reels.

        Returns:
            The container ID.
        """
        if image_url and video_url:
            raise ValueError("Provide either image_url or video_url, not both")

        kind = media_type.upper()
        if kind in {"IMAGE", "STORIES"}:
            if not image_url and not video_url:
                raise ValueError(f"image_url or video_url is required for {kind} posts")
            payload = {"caption": caption}
            if kind == "STORIES":
                payload["media_type"] = "STORIES"
            if image_url:
                payload["image_url"] = image_url
            else:
                payload["video_url"] = video_url
        else:
            if not video_url:
                raise ValueError("video_url is required for video/reels posts")
            payload = {
                "video_url": video_url,
                "caption": caption,
                "media_type": kind,
            }

        if is_carousel_item:
            payload["is_carousel_item"] = "true"

        if audio_configuration:
            payload["audio_configuration"] = audio_configuration

        result = self._request("POST", f"{self.ig_user_id}/media", data=payload)
        container_id = result.get("id")
        if not container_id:
            raise InstagramAPIError("Container creation succeeded but no id returned", payload=result)

        logger.info("Created container %s", container_id)
        return container_id

    def get_container_status(self, container_id: str) -> str:
        """Check the status of a media container.

        Args:
            container_id: The container ID.

        Returns:
            Status code string (FINISHED, ERROR, EXPIRED, etc.).
        """
        result = self._request(
            "GET",
            container_id,
            params={"fields": "status_code,status"},
        )
        return result.get("status_code", "UNKNOWN")

    def wait_for_container(
        self,
        container_id: str,
        *,
        timeout_seconds: int = 300,
        poll_interval_seconds: float = 5.0,
    ) -> None:
        """Poll container status until FINISHED or timeout.

        Args:
            container_id: The container ID.
            timeout_seconds: Max wait time.
            poll_interval_seconds: Seconds between polls.
        """
        deadline = time.monotonic() + timeout_seconds

        while time.monotonic() < deadline:
            status = self.get_container_status(container_id)
            logger.info("Container %s status: %s", container_id, status)

            if status == "FINISHED":
                return
            if status in {"ERROR", "EXPIRED"}:
                raise InstagramAPIError(f"Container {container_id} failed with status {status}")

            time.sleep(poll_interval_seconds)

        raise TimeoutError(
            f"Container {container_id} not ready after {timeout_seconds}s"
        )

    def publish_container(self, container_id: str) -> str:
        """Publish a container that is in FINISHED status.

        Args:
            container_id: The container ID.

        Returns:
            The published media ID.
        """
        result = self._request(
            "POST",
            f"{self.ig_user_id}/media_publish",
            data={"creation_id": container_id},
        )
        media_id = result.get("id")
        if not media_id:
            raise InstagramAPIError("Publish succeeded but no media id returned", payload=result)
        logger.info("Published media %s", media_id)
        return media_id

    def list_media(self, *, limit: int = 25) -> list[MediaItem]:
        """List recent media items from the profile.

        Args:
            limit: Max items to fetch.

        Returns:
            List of MediaItem instances.
        """
        result = self._request(
            "GET",
            f"{self.ig_user_id}/media",
            params={"fields": "id,caption,timestamp,media_type", "limit": limit},
        )
        items: list[MediaItem] = []
        for row in result.get("data", []):
            items.append(
                MediaItem(
                    media_id=row.get("id", ""),
                    caption=(row.get("caption") or "")[:120],
                    timestamp=row.get("timestamp", ""),
                    media_type=row.get("media_type", ""),
                )
            )
        return items

    def delete_media(self, media_id: str, *, access_token: str | None = None) -> bool:
        """Delete IG media. Requires Facebook Login token (EAA...) + instagram_manage_contents."""
        token = access_token or self.access_token
        if token.startswith("IGA"):
            raise InstagramAPIError(
                "Delete requires a Facebook Login token (EAA...) with instagram_manage_contents. "
                "Your META_ACCESS_TOKEN is IGA (Instagram Login) which can publish but not delete. "
                "Set META_FB_ACCESS_TOKEN in .env — see docs/DELETE_POSTS_SETUP.md"
            )
        # Force graph.facebook.com for delete even if publisher was created with IGA defaults
        url = f"https://graph.facebook.com/{self.api_version}/{media_id.lstrip('/')}"
        response = self.session.delete(url, params={"access_token": token}, timeout=60)
        try:
            payload = response.json()
        except ValueError as exc:
            raise InstagramAPIError(
                f"Non-JSON delete response ({response.status_code}): {response.text[:500]}",
                status_code=response.status_code,
            ) from exc
        if not response.ok or "error" in payload:
            error = payload.get("error", {})
            raise InstagramAPIError(
                error.get("message", response.text),
                status_code=response.status_code,
                payload=payload,
            )
        return bool(payload.get("success") or payload.get("deleted"))

    # ── Comment methods ──────────────────────────────────────────────────

    def get_media_comments(
        self,
        media_id: str,
        *,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        """Fetch comments on a media post.

        Args:
            media_id: The IG media ID.
            limit: Max comments to return (default 25).

        Returns:
            List of comment dicts with id, text, timestamp, username, etc.
        """
        result = self._request(
            "GET",
            f"{media_id}/comments",
            params={"fields": "id,text,timestamp,username,like_count", "limit": str(limit)},
        )
        return result.get("data", [])

    def get_comment_replies(self, comment_id: str, *, limit: int = 25) -> list[dict[str, Any]]:
        """Fetch replies to a specific comment.

        Args:
            comment_id: The comment ID.
            limit: Max replies to return.

        Returns:
            List of reply dicts.
        """
        result = self._request(
            "GET",
            f"{comment_id}/replies",
            params={"fields": "id,text,timestamp,username,like_count", "limit": str(limit)},
        )
        return result.get("data", [])

    def reply_to_comment(
        self,
        comment_id: str,
        message: str,
    ) -> str:
        """Reply to an existing comment on a media post.

        Args:
            comment_id: The comment ID to reply to.
            message: Reply text.

        Returns:
            The new reply ID.
        """
        result = self._request(
            "POST",
            f"{comment_id}/replies",
            data={"message": message},
        )
        return result.get("id", "")

    def reply_to_media(
        self,
        media_id: str,
        message: str,
    ) -> str:
        """Post a top-level comment on a media post.

        Args:
            media_id: The IG media ID.
            message: Comment text.

        Returns:
            The new comment ID.
        """
        result = self._request(
            "POST",
            f"{media_id}/comments",
            data={"message": message},
        )
        return result.get("id", "")

    def create_resumable_video_container(
        self,
        *,
        caption: str,
        media_type: str = "REELS",
    ) -> tuple[str, str]:
        """Start resumable upload session. Returns (container_id, upload_uri)."""
        result = self._request(
            "POST",
            f"{self.ig_user_id}/media",
            data={
                "media_type": media_type.upper(),
                "upload_type": "resumable",
                "caption": caption,
            },
        )
        container_id = result.get("id")
        upload_uri = result.get("uri", "")
        if not container_id:
            raise InstagramAPIError("No container id from resumable session", payload=result)
        logger.info("Resumable container %s", container_id)
        return container_id, upload_uri

    def upload_video_resumable(
        self,
        container_id: str,
        video_bytes: bytes,
        *,
        upload_uri: str = "",
    ) -> None:
        """Upload MP4 bytes directly to Meta (no public URL needed)."""
        url = upload_uri or f"https://rupload.facebook.com/ig-api-upload/{self.api_version}/{container_id}"
        headers = {
            "Authorization": f"OAuth {self.access_token}",
            "offset": "0",
            "file_size": str(len(video_bytes)),
            "Content-Type": "application/octet-stream",
        }
        response = self.session.post(url, headers=headers, data=video_bytes, timeout=300)
        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text[:500]}

        if not response.ok or payload.get("success") is False:
            error = payload.get("error", payload)
            raise InstagramAPIError(
                f"Resumable upload failed: {error}",
                status_code=response.status_code,
                payload=payload if isinstance(payload, dict) else {"error": str(payload)},
            )
        logger.info("Uploaded %d bytes to Meta", len(video_bytes))

    def publish_reel_resumable(
        self,
        *,
        caption: str,
        video_bytes: bytes,
        media_type: str = "REELS",
        timeout_seconds: int = 600,
    ) -> PublishResult:
        """Full reel flow: resumable upload → poll → publish."""
        container_id, upload_uri = self.create_resumable_video_container(
            caption=caption, media_type=media_type
        )
        self.upload_video_resumable(container_id, video_bytes, upload_uri=upload_uri)
        self.wait_for_container(container_id, timeout_seconds=timeout_seconds, poll_interval_seconds=8.0)
        media_id = self.publish_container(container_id)
        return PublishResult(container_id=container_id, media_id=media_id)

    def create_carousel_container(
        self,
        *,
        caption: str,
        children_ids: list[str],
    ) -> str:
        """Create a carousel container referencing already-created child containers."""
        result = self._request(
            "POST",
            f"{self.ig_user_id}/media",
            data={
                "media_type": "CAROUSEL",
                "children": ",".join(children_ids),
                "caption": caption,
            },
        )
        container_id = result.get("id")
        if not container_id:
            raise InstagramAPIError("Carousel container creation failed: no id", payload=result)
        logger.info("Created carousel container %s with %d children", container_id, len(children_ids))
        return container_id

    def publish_post(
        self,
        *,
        caption: str,
        image_url: str | None = None,
        video_url: str | None = None,
        media_type: str = "IMAGE",
        wait_for_video: bool = True,
        video_bytes: bytes | None = None,
        audio_configuration: dict | None = None,
    ) -> PublishResult:
        """Publish a post (image, video, reel, or carousel) in one call.

        Args:
            caption: Post caption.
            image_url: Public image URL.
            video_url: Public video URL.
            media_type: IMAGE, VIDEO, REELS, or STORIES.
            wait_for_video: Whether to poll until container is ready.
            video_bytes: Raw video bytes for resumable upload.
            audio_configuration: Audio config for reels.

        Returns:
            PublishResult with container and media IDs.
        """
        if video_bytes and not video_url:
            if self.access_token.startswith("IGA"):
                raise InstagramAPIError(
                    "Instagram Login (IGA) tokens require a public video_url. "
                    "Host the MP4 first (host_video_public) or pass --video-url."
                )
            return self.publish_reel_resumable(
                caption=caption, video_bytes=video_bytes, media_type=media_type
            )

        container_id = self.create_media_container(
            caption=caption,
            image_url=image_url,
            video_url=video_url,
            media_type=media_type,
            audio_configuration=audio_configuration,
        )

        if wait_for_video:
            self.wait_for_container(container_id)

        media_id = self.publish_container(container_id)
        return PublishResult(container_id=container_id, media_id=media_id)
