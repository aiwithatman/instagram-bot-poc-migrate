"""Load configuration from environment."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    meta_app_id: str
    meta_app_secret: str
    meta_access_token: str
    ig_token: str
    ig_user_id: str
    graph_api_version: str
    openai_api_key: str
    imgbb_api_key: str
    ig_brand_name: str

    @classmethod
    def from_env(cls, env_file: str | None = ".env", *, require_meta: bool = True) -> Settings:
        """Load settings from a .env file.

        Args:
            env_file: Path to .env file.
            require_meta: Whether to require Meta API credentials.

        Returns:
            A Settings instance.
        """
        load_dotenv(env_file)

        fields = {
            "meta_app_id": "META_APP_ID",
            "meta_app_secret": "META_APP_SECRET",
            "meta_access_token": "META_ACCESS_TOKEN",
            "ig_user_id": "IG_USER_ID",
            "ig_token": "IG_TOKEN",
        }

        values: dict[str, str] = {}
        missing: list[str] = []
        for key, env_name in fields.items():
            value = os.getenv(env_name, "").strip()
            if not value and require_meta:
                missing.append(env_name)
            values[key] = value

        if missing:
            raise ValueError(
                f"Missing required environment variables: {', '.join(missing)}. "
                "Copy .env.example to .env and fill in values."
            )

        return cls(
            **values,
            graph_api_version=os.getenv("GRAPH_API_VERSION", "v22.0").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            imgbb_api_key=os.getenv("IMGBB_API_KEY", "").strip(),
            ig_brand_name=os.getenv("IG_BRAND_NAME", "Anime News Daily").strip(),
        )

    @property
    def has_meta_credentials(self) -> bool:
        """Whether Meta API credentials are configured."""
        return all([self.meta_access_token, self.ig_user_id])

    @property
    def has_openai(self) -> bool:
        """Whether an OpenAI API key is configured."""
        return bool(self.openai_api_key)

    @property
    def has_imgbb(self) -> bool:
        """Whether an ImgBB API key is configured."""
        return bool(self.imgbb_api_key)
