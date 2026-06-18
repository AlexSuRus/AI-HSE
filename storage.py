"""Local JSON persistence."""

from __future__ import annotations

import json
from pathlib import Path

from config import get_settings
from models import BrandProfile, WarRoomSession


settings = get_settings()
DATA_DIR = Path(settings.data_dir)
PROFILES_FILE = DATA_DIR / "brand_profiles.json"
SESSIONS_FILE = DATA_DIR / "war_room_sessions.json"


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _read_json_list(path: Path) -> list[dict]:
    ensure_data_dir()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


def _write_json_list(path: Path, data: list[dict]) -> None:
    ensure_data_dir()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_profiles() -> list[BrandProfile]:
    return [BrandProfile.from_dict(item) for item in _read_json_list(PROFILES_FILE) if isinstance(item, dict)]


def save_profile(profile: BrandProfile) -> None:
    profiles = load_profiles()
    replaced = False
    for index, existing in enumerate(profiles):
        if existing.id == profile.id:
            profiles[index] = profile
            replaced = True
            break
    if not replaced:
        profiles.append(profile)
    _write_json_list(PROFILES_FILE, [item.to_dict() for item in profiles])


def get_profile(profile_id: str) -> BrandProfile | None:
    for profile in load_profiles():
        if profile.id == profile_id:
            return profile
    return None


def load_sessions() -> list[WarRoomSession]:
    sessions = [WarRoomSession.from_dict(item) for item in _read_json_list(SESSIONS_FILE) if isinstance(item, dict)]
    return sorted(sessions, key=lambda item: item.created_at, reverse=True)


def save_session(session: WarRoomSession) -> None:
    sessions = load_sessions()
    replaced = False
    for index, existing in enumerate(sessions):
        if existing.id == session.id:
            sessions[index] = session
            replaced = True
            break
    if not replaced:
        sessions.append(session)
    _write_json_list(SESSIONS_FILE, [item.to_dict() for item in sessions])
