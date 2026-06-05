from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class BotConfigError(ValueError):
    """Raised when Telegram bot configuration is invalid."""


@dataclass(frozen=True)
class BotConfig:
    token: str
    allowed_chat_id: int
    work_dir: Path = Path(".gena-bot-work")
    log_level: str = "INFO"
    max_source_words: int = 20_000
    min_seconds_between_jobs: int = 5

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "BotConfig":
        token = env.get("BOT_API_TOKEN", "").strip()
        if not token:
            raise BotConfigError("BOT_API_TOKEN is required")

        raw_chat_id = env.get("CHAT_ID", "").strip()
        try:
            allowed_chat_id = int(raw_chat_id)
        except ValueError as exc:
            raise BotConfigError("CHAT_ID must be an integer") from exc

        work_dir = Path(env.get("BOT_WORK_DIR", ".gena-bot-work")).expanduser()
        log_level = env.get("BOT_LOG_LEVEL", "INFO").strip().upper() or "INFO"
        max_source_words = _read_int(env, "BOT_MAX_SOURCE_WORDS", default=20_000)
        min_seconds_between_jobs = _read_int(
            env,
            "BOT_MIN_SECONDS_BETWEEN_JOBS",
            default=5,
        )
        return cls(
            token=token,
            allowed_chat_id=allowed_chat_id,
            work_dir=work_dir,
            log_level=log_level,
            max_source_words=max_source_words,
            min_seconds_between_jobs=min_seconds_between_jobs,
        )


def _read_int(env: Mapping[str, str], name: str, *, default: int) -> int:
    raw_value = env.get(name, "").strip()
    if not raw_value:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise BotConfigError(f"{name} must be an integer") from exc
    if value < 0:
        raise BotConfigError(f"{name} must be non-negative")
    return value
