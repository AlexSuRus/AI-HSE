"""Application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    demo_mode: bool
    data_dir: str = "data"


def get_settings() -> Settings:
    api_key = os.getenv("GEMINI_API_KEY")
    forced_demo = os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}
    return Settings(
        gemini_api_key=api_key,
        demo_mode=forced_demo or not bool(api_key),
    )
