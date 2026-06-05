from __future__ import annotations

import asyncio
import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton
from aiogram.types import InlineKeyboardMarkup, Message
from dotenv import load_dotenv

from gena_bot.bot.config import BotConfig
from gena_bot.bot.service import (
    BotUsageLimits,
    BotTranslationArtifact,
    BotTranslationService,
    BusyError,
    NoEnglishTranslationError,
    RateLimitError,
    SourceEmptyError,
    SourceTooLargeError,
)
from gena_bot.bot.state import JsonBotStateStore

UKRAINIAN_CALLBACK_PREFIX = "uk:"
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class BotRuntime:
    config: BotConfig
    service: BotTranslationService


def build_dispatcher(runtime: BotRuntime) -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher["runtime"] = runtime
    dispatcher.include_router(build_router())
    return dispatcher


def build_router() -> Router:
    router = Router(name="gena_bot.telegram")

    @router.message(CommandStart())
    async def start(message: Message, runtime: BotRuntime) -> None:
        if not await _ensure_allowed(message, runtime):
            return
        await message.answer(
            "Вітаю. Надішліть DOCX-файл з транскриптом, і я підготую "
            "англійський PDF-переклад. Після цього можна буде згенерувати "
            "українську версію кнопкою під результатом."
        )

    @router.message(F.document)
    async def document(message: Message, bot: Bot, runtime: BotRuntime) -> None:
        if not await _ensure_allowed(message, runtime):
            return
        if message.document is None:
            await message.answer("Надішліть, будь ласка, DOCX-файл як документ.")
            return
        if not _is_docx(message.document.file_name):
            await message.answer("Потрібен саме DOCX-файл. Надішліть документ із розширенням .docx.")
            return

        if runtime.service.is_busy:
            await message.answer("Зараз уже обробляю файл. Дочекайтеся завершення поточного перекладу.")
            return

        work_dir = _create_work_dir(runtime.config.work_dir, message.chat.id)
        source_path = work_dir / _safe_filename(message.document.file_name or "source.docx")
        try:
            await message.answer("Файл отримано. Завантажую документ...")
            await bot.download(message.document, destination=source_path)
            await message.answer("Перекладаю англійською та готую PDF. Це може зайняти кілька хвилин.")
            artifact = await runtime.service.translate_english(
                chat_id=message.chat.id,
                source_path=source_path,
                output_dir=work_dir,
            )
            await _send_artifact(
                message,
                artifact,
                caption="Готово: англійський переклад.",
                reply_markup=_ukrainian_keyboard(artifact.job_id),
            )
        except BusyError:
            await message.answer("Зараз уже обробляю інший файл. Спробуйте трохи пізніше.")
        except SourceTooLargeError:
            await message.answer(
                f"Файл завеликий. Максимум: {runtime.config.max_source_words} слів."
            )
        except SourceEmptyError:
            await message.answer("Не знайшов текст для перекладу в цьому DOCX-файлі.")
        except RateLimitError:
            await message.answer("Забагато запитів поспіль. Спробуйте трохи пізніше.")
        except Exception:
            LOGGER.exception("Failed to process DOCX for chat_id=%s", message.chat.id)
            await message.answer("Не вдалося обробити файл. Перевірте DOCX або спробуйте ще раз.")

    @router.callback_query(F.data.startswith(UKRAINIAN_CALLBACK_PREFIX))
    async def ukrainian(callback: CallbackQuery, runtime: BotRuntime) -> None:
        message = callback.message
        if not isinstance(message, Message):
            await callback.answer("Немає повідомлення для відповіді.", show_alert=True)
            return
        if message.chat.id != runtime.config.allowed_chat_id:
            LOGGER.warning("Unauthorized callback from chat_id=%s", message.chat.id)
            await callback.answer("Доступ заборонено.", show_alert=True)
            return

        if runtime.service.is_busy:
            await callback.answer("Зараз уже виконую переклад.", show_alert=True)
            return

        job_id = _job_id_from_callback(callback.data)
        if job_id is None:
            await callback.answer("Некоректна кнопка перекладу.", show_alert=True)
            return

        try:
            await callback.answer("Готую українську версію...")
            await message.answer("Перекладаю українською на основі англійської версії.")
            artifact = await runtime.service.translate_ukrainian(
                chat_id=message.chat.id,
                job_id=job_id,
            )
            await _send_artifact(message, artifact, caption="Готово: український переклад.")
        except NoEnglishTranslationError:
            await message.answer("Спочатку надішліть DOCX-файл і дочекайтеся англійського перекладу.")
        except BusyError:
            await message.answer("Зараз уже обробляю інший файл. Спробуйте трохи пізніше.")
        except Exception:
            LOGGER.exception("Failed to generate Ukrainian PDF for chat_id=%s", message.chat.id)
            await message.answer("Не вдалося згенерувати українську версію. Спробуйте ще раз.")

    @router.message()
    async def fallback(message: Message, runtime: BotRuntime) -> None:
        if not await _ensure_allowed(message, runtime):
            return
        await message.answer("Надішліть DOCX-файл як документ.")

    return router


async def _ensure_allowed(message: Message, runtime: BotRuntime) -> bool:
    if message.chat.id == runtime.config.allowed_chat_id:
        return True
    LOGGER.warning("Unauthorized message from chat_id=%s", message.chat.id)
    await message.answer("Доступ заборонено.")
    return False


async def _send_artifact(
    message: Message,
    artifact: BotTranslationArtifact,
    *,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    await message.answer_document(
        FSInputFile(artifact.pdf_path, filename=artifact.pdf_path.name),
        caption=caption,
        reply_markup=reply_markup,
    )
    if artifact.warnings:
        warnings = "\n".join(f"- {warning.message}" for warning in artifact.warnings)
        LOGGER.warning("Translation warnings for %s:\n%s", artifact.document.language, warnings)
        await message.answer(f"Попередження перевірки:\n{warnings}")


def _ukrainian_keyboard(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Згенерувати українську версію",
                    callback_data=f"{UKRAINIAN_CALLBACK_PREFIX}{job_id}",
                )
            ]
        ]
    )


def _is_docx(filename: str | None) -> bool:
    return bool(filename and filename.lower().endswith(".docx"))


def _safe_filename(filename: str) -> str:
    return Path(filename).name or "source.docx"


def _create_work_dir(base_dir: Path, chat_id: int) -> Path:
    path = base_dir / str(chat_id) / uuid4().hex
    path.mkdir(parents=True, exist_ok=True)
    return path


def _job_id_from_callback(data: str | None) -> str | None:
    if not data or not data.startswith(UKRAINIAN_CALLBACK_PREFIX):
        return None
    job_id = data[len(UKRAINIAN_CALLBACK_PREFIX) :]
    if not job_id:
        return None
    return job_id


async def run_bot() -> None:
    load_dotenv()
    config = BotConfig.from_env(os.environ)
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    runtime = BotRuntime(
        config=config,
        service=BotTranslationService(
            state_store=JsonBotStateStore(config.work_dir / "state.json"),
            limits=BotUsageLimits(
                max_source_words=config.max_source_words,
                min_seconds_between_jobs=config.min_seconds_between_jobs,
            ),
        ),
    )
    dispatcher = build_dispatcher(runtime)
    bot = Bot(token=config.token)
    LOGGER.info("Starting Telegram bot for chat_id=%s", config.allowed_chat_id)
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()
        _cleanup_empty_work_root(config.work_dir)


def main() -> None:
    asyncio.run(run_bot())


def _cleanup_empty_work_root(path: Path) -> None:
    if path.exists() and not any(path.iterdir()):
        shutil.rmtree(path)
