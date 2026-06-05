from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gena_bot.openai_provider import OpenAITranscriptTranslator
from gena_bot.pdf_writer import write_translated_pdf
from gena_bot.translation import (
    CanonicalTranslator,
    SourceDocument,
    TranslatedDocument,
    TranslationWarning,
    load_source_document,
    output_pdf_path,
    translate_transcript,
    validate_ukrainian_translation,
)

SourceLoader = Callable[[Path], SourceDocument]
TranslatorFactory = Callable[[], CanonicalTranslator]


class BusyError(RuntimeError):
    """Raised when the single-client bot is already processing a job."""


class NoEnglishTranslationError(RuntimeError):
    """Raised when Ukrainian translation is requested before English exists."""


@dataclass(frozen=True)
class BotTranslationArtifact:
    document: TranslatedDocument
    pdf_path: Path
    warnings: list[TranslationWarning]


@dataclass(frozen=True)
class EnglishTranslationState:
    document: TranslatedDocument
    source_path: Path


class BotTranslationService:
    def __init__(
        self,
        *,
        translator_factory: TranslatorFactory | None = None,
    ) -> None:
        self._translator_factory = translator_factory or OpenAITranscriptTranslator
        self._lock = asyncio.Lock()
        self._english_by_chat: dict[int, EnglishTranslationState] = {}

    @property
    def is_busy(self) -> bool:
        return self._lock.locked()

    async def translate_english(
        self,
        *,
        chat_id: int,
        source_path: Path,
        output_dir: Path,
        source_loader: SourceLoader = load_source_document,
    ) -> BotTranslationArtifact:
        if self._lock.locked():
            raise BusyError("Another translation job is already running")

        async with self._lock:
            artifact = await asyncio.to_thread(
                self._translate_english_sync,
                source_path,
                output_dir,
                source_loader,
            )
            self._english_by_chat[chat_id] = EnglishTranslationState(
                document=artifact.document,
                source_path=source_path,
            )
            return artifact

    async def translate_ukrainian(
        self,
        *,
        chat_id: int,
        output_dir: Path,
    ) -> BotTranslationArtifact:
        state = self._english_by_chat.get(chat_id)
        if state is None:
            raise NoEnglishTranslationError("No English translation is available")
        if self._lock.locked():
            raise BusyError("Another translation job is already running")

        async with self._lock:
            return await asyncio.to_thread(
                self._translate_ukrainian_sync,
                state,
                output_dir,
            )

    def _translate_english_sync(
        self,
        source_path: Path,
        output_dir: Path,
        source_loader: SourceLoader,
    ) -> BotTranslationArtifact:
        source = source_loader(source_path)
        result = translate_transcript(
            source,
            translator=self._translator_factory(),
            include_ukrainian=False,
        )
        pdf_path = output_pdf_path(
            source_path,
            language_suffix="EN",
            output_dir=output_dir,
        )
        write_translated_pdf(result.english, pdf_path)
        return BotTranslationArtifact(
            document=result.english,
            pdf_path=pdf_path,
            warnings=result.warnings or [],
        )

    def _translate_ukrainian_sync(
        self,
        state: EnglishTranslationState,
        output_dir: Path,
    ) -> BotTranslationArtifact:
        translator = self._translator_factory()
        ukrainian = translator.translate_english_to_ukrainian(state.document)
        warnings = validate_ukrainian_translation(state.document, ukrainian)
        pdf_path = output_pdf_path(
            state.source_path,
            language_suffix="UK",
            output_dir=output_dir,
        )
        write_translated_pdf(ukrainian, pdf_path)
        return BotTranslationArtifact(
            document=ukrainian,
            pdf_path=pdf_path,
            warnings=warnings,
        )
