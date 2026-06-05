from pathlib import Path

import pytest

from gena_bot.bot.config import BotConfig, BotConfigError


def test_bot_config_reads_required_env_values(tmp_path: Path) -> None:
    config = BotConfig.from_env(
        {
            "BOT_API_TOKEN": "123:token",
            "CHAT_ID": "42",
            "BOT_WORK_DIR": str(tmp_path),
            "BOT_LOG_LEVEL": "debug",
        }
    )

    assert config.token == "123:token"
    assert config.allowed_chat_id == 42
    assert config.work_dir == tmp_path
    assert config.log_level == "DEBUG"


def test_bot_config_rejects_missing_token() -> None:
    with pytest.raises(BotConfigError, match="BOT_API_TOKEN"):
        BotConfig.from_env({"CHAT_ID": "42"})


def test_bot_config_rejects_invalid_chat_id() -> None:
    with pytest.raises(BotConfigError, match="CHAT_ID"):
        BotConfig.from_env({"BOT_API_TOKEN": "123:token", "CHAT_ID": "not-int"})
