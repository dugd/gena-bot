from __future__ import annotations

import asyncio
import hashlib
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from gena_bot.bot.state import BotJobState, JsonBotStateStore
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


class SourceTooLargeError(ValueError):
    """Raised when the source transcript exceeds configured limits."""


class SourceEmptyError(ValueError):
    """Raised when the source transcript has no useful text."""


class RateLimitError(RuntimeError):
    """Raised when a new generation is requested too soon."""


@dataclass(frozen=True)
class BotUsageLimits:
    max_source_words: int = 20_000
    min_seconds_between_jobs: int = 5


@dataclass(frozen=True)
class BotTranslationArtifact:
    job_id: str
    document: TranslatedDocument
    pdf_path: Path
    warnings: list[TranslationWarning]


class BotTranslationService:
    def __init__(
        self,
        *,
        translator_factory: TranslatorFactory | None = None,
        state_store: JsonBotStateStore | None = None,
        limits: BotUsageLimits | None = None,
    ) -> None:
        self._translator_factory = translator_factory or OpenAITranscriptTranslator
        self._state_store = state_store
        self._limits = limits or BotUsageLimits()
        self._lock = asyncio.Lock()
        self._jobs: dict[tuple[int, str], BotJobState] = {}
        self._latest_by_hash: dict[tuple[int, str], str] = {}
        if self._state_store is not None:
            self._load_state()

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
                chat_id,
                source_path,
                output_dir,
                source_loader,
            )
            return artifact

    async def translate_ukrainian(
        self,
        *,
        chat_id: int,
        job_id: str,
    ) -> BotTranslationArtifact:
        state = self._jobs.get((chat_id, job_id))
        if state is None:
            raise NoEnglishTranslationError("No English translation is available")
        if self._lock.locked():
            raise BusyError("Another translation job is already running")

        if state.ukrainian_document is not None and state.ukrainian_pdf_path is not None:
            return BotTranslationArtifact(
                job_id=state.job_id,
                document=state.ukrainian_document,
                pdf_path=state.ukrainian_pdf_path,
                warnings=state.ukrainian_warnings or [],
            )

        async with self._lock:
            return await asyncio.to_thread(
                self._translate_ukrainian_sync,
                state,
            )

    def _translate_english_sync(
        self,
        chat_id: int,
        source_path: Path,
        output_dir: Path,
        source_loader: SourceLoader,
    ) -> BotTranslationArtifact:
        source_hash = _sha256_file(source_path)
        duplicate = self._find_existing_english(chat_id, source_hash)
        if duplicate is not None:
            return BotTranslationArtifact(
                job_id=duplicate.job_id,
                document=duplicate.english_document,
                pdf_path=duplicate.english_pdf_path,
                warnings=duplicate.english_warnings,
            )

        self._enforce_rate_limit(chat_id)
        source = source_loader(source_path)
        _validate_source_size(source, self._limits.max_source_words)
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
        now = time.time()
        job = BotJobState(
            job_id=output_dir.name,
            chat_id=chat_id,
            source_path=source_path,
            source_hash=source_hash,
            english_document=result.english,
            english_pdf_path=pdf_path,
            english_warnings=result.warnings or [],
            created_at=now,
            updated_at=now,
        )
        self._save_job(job)
        return BotTranslationArtifact(
            job_id=job.job_id,
            document=result.english,
            pdf_path=pdf_path,
            warnings=result.warnings or [],
        )

    def _translate_ukrainian_sync(
        self,
        state: BotJobState,
    ) -> BotTranslationArtifact:
        translator = self._translator_factory()
        ukrainian = translator.translate_english_to_ukrainian(state.english_document)
        warnings = validate_ukrainian_translation(state.english_document, ukrainian)
        pdf_path = output_pdf_path(
            state.source_path,
            language_suffix="UK",
            output_dir=state.source_path.parent,
        )
        write_translated_pdf(ukrainian, pdf_path)
        updated = replace(
            self._jobs[(state.chat_id, state.job_id)],
            ukrainian_document=ukrainian,
            ukrainian_pdf_path=pdf_path,
            ukrainian_warnings=warnings,
            updated_at=time.time(),
        )
        self._save_job(updated)
        return BotTranslationArtifact(
            job_id=state.job_id,
            document=ukrainian,
            pdf_path=pdf_path,
            warnings=warnings,
        )

    def _load_state(self) -> None:
        assert self._state_store is not None
        for job in self._state_store.load_jobs():
            self._jobs[(job.chat_id, job.job_id)] = job
            self._latest_by_hash[(job.chat_id, job.source_hash)] = job.job_id

    def _save_job(self, job: BotJobState) -> None:
        self._jobs[(job.chat_id, job.job_id)] = job
        self._latest_by_hash[(job.chat_id, job.source_hash)] = job.job_id
        if self._state_store is not None:
            self._state_store.save_jobs(list(self._jobs.values()))

    def _find_existing_english(self, chat_id: int, source_hash: str) -> BotJobState | None:
        job_id = self._latest_by_hash.get((chat_id, source_hash))
        if job_id is None:
            return None
        job = self._jobs.get((chat_id, job_id))
        if job is None or not job.english_pdf_path.exists():
            return None
        return job

    def _enforce_rate_limit(self, chat_id: int) -> None:
        if self._limits.min_seconds_between_jobs <= 0:
            return
        latest = max(
            (job.created_at for job in self._jobs.values() if job.chat_id == chat_id),
            default=None,
        )
        if latest is None:
            return
        elapsed = time.time() - latest
        if elapsed < self._limits.min_seconds_between_jobs:
            raise RateLimitError("New translation requested too soon")


def _validate_source_size(source: SourceDocument, max_words: int) -> None:
    word_count = len(re.findall(r"\S+", source.text))
    if word_count == 0:
        raise SourceEmptyError("Source transcript is empty")
    if word_count > max_words:
        raise SourceTooLargeError(
            f"Source transcript has {word_count} words, limit is {max_words}"
        )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
