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
        return cls(
            token=token,
            allowed_chat_id=allowed_chat_id,
            work_dir=work_dir,
            log_level=log_level,
        )
