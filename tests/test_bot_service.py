from pathlib import Path
import asyncio

import pytest

from gena_bot.bot.service import (
    BotUsageLimits,
    BotTranslationService,
    BusyError,
    NoEnglishTranslationError,
    SourceTooLargeError,
)
from gena_bot.bot.state import JsonBotStateStore
from gena_bot.translation import SourceDocument, TranslatedDocument


class FakeTranslator:
    def __init__(self) -> None:
        self.english_calls = 0
        self.ukrainian_calls = 0
        self.block_english = False
        self.release_english = False

    def translate_to_english(self, source: SourceDocument) -> TranslatedDocument:
        self.english_calls += 1
        while self.block_english and not self.release_english:
            pass
        return TranslatedDocument(
            title=source.title,
            language="en",
            paragraphs=["English text 42."],
        )

    def translate_english_to_ukrainian(
        self,
        english: TranslatedDocument,
    ) -> TranslatedDocument:
        self.ukrainian_calls += 1
        return TranslatedDocument(
            title=english.title,
            language="uk",
            paragraphs=[f"Український переклад з: {english.text}"],
        )


def fake_loader(path: Path) -> SourceDocument:
    return SourceDocument(title=path.stem, text="Tekst 42.")


def test_service_saves_english_state_and_generates_ukrainian_from_it(
    tmp_path: Path,
) -> None:
    asyncio.run(_assert_service_saves_english_state(tmp_path))


async def _assert_service_saves_english_state(tmp_path: Path) -> None:
    translator = FakeTranslator()
    service = BotTranslationService(
        translator_factory=lambda: translator,
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    english = await service.translate_english(
        chat_id=42,
        source_path=source_path,
        output_dir=tmp_path,
        source_loader=fake_loader,
    )
    ukrainian = await service.translate_ukrainian(chat_id=42, job_id=english.job_id)

    assert english.document.language == "en"
    assert english.job_id == tmp_path.name
    assert english.pdf_path.name == "lecture_EN.pdf"
    assert ukrainian.document.language == "uk"
    assert ukrainian.pdf_path.name == "lecture_UK.pdf"
    assert "English text 42." in ukrainian.document.text
    assert translator.english_calls == 1
    assert translator.ukrainian_calls == 1


def test_service_rejects_ukrainian_without_saved_english(
    tmp_path: Path,
) -> None:
    asyncio.run(_assert_service_rejects_missing_english(tmp_path))


async def _assert_service_rejects_missing_english(tmp_path: Path) -> None:
    service = BotTranslationService(translator_factory=FakeTranslator)

    with pytest.raises(NoEnglishTranslationError):
        await service.translate_ukrainian(chat_id=42, job_id="missing")


def test_service_allows_only_one_active_job(tmp_path: Path) -> None:
    asyncio.run(_assert_service_allows_only_one_active_job(tmp_path))


async def _assert_service_allows_only_one_active_job(tmp_path: Path) -> None:
    translator = FakeTranslator()
    translator.block_english = True
    service = BotTranslationService(
        translator_factory=lambda: translator,
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    first_job = service.translate_english(
        chat_id=42,
        source_path=source_path,
        output_dir=tmp_path,
        source_loader=fake_loader,
    )
    task = asyncio.create_task(first_job)

    while not service.is_busy:
        await asyncio.sleep(0)

    with pytest.raises(BusyError):
        await service.translate_english(
            chat_id=42,
            source_path=source_path,
            output_dir=tmp_path,
            source_loader=fake_loader,
        )

    translator.release_english = True
    await task


def test_service_restores_english_state_after_restart(tmp_path: Path) -> None:
    asyncio.run(_assert_service_restores_english_state_after_restart(tmp_path))


async def _assert_service_restores_english_state_after_restart(tmp_path: Path) -> None:
    store = JsonBotStateStore(tmp_path / "state.json")
    first_translator = FakeTranslator()
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    first = BotTranslationService(
        translator_factory=lambda: first_translator,
        state_store=store,
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    english = await first.translate_english(
        chat_id=42,
        source_path=source_path,
        output_dir=tmp_path,
        source_loader=fake_loader,
    )

    second_translator = FakeTranslator()
    second = BotTranslationService(
        translator_factory=lambda: second_translator,
        state_store=store,
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    ukrainian = await second.translate_ukrainian(chat_id=42, job_id=english.job_id)

    assert ukrainian.document.language == "uk"
    assert "English text 42." in ukrainian.document.text
    assert second_translator.english_calls == 0
    assert second_translator.ukrainian_calls == 1


def test_service_ignores_corrupt_persistent_state(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    state_path.write_text("{not json", encoding="utf-8")

    service = BotTranslationService(
        translator_factory=FakeTranslator,
        state_store=JsonBotStateStore(state_path),
    )

    assert not service.is_busy


def test_service_reuses_existing_ukrainian_translation(tmp_path: Path) -> None:
    asyncio.run(_assert_service_reuses_existing_ukrainian_translation(tmp_path))


async def _assert_service_reuses_existing_ukrainian_translation(tmp_path: Path) -> None:
    translator = FakeTranslator()
    service = BotTranslationService(
        translator_factory=lambda: translator,
        state_store=JsonBotStateStore(tmp_path / "state.json"),
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    english = await service.translate_english(
        chat_id=42,
        source_path=source_path,
        output_dir=tmp_path,
        source_loader=fake_loader,
    )
    first = await service.translate_ukrainian(chat_id=42, job_id=english.job_id)
    second = await service.translate_ukrainian(chat_id=42, job_id=english.job_id)

    assert first.pdf_path == second.pdf_path
    assert translator.ukrainian_calls == 1


def test_service_reuses_existing_english_for_same_file_hash(tmp_path: Path) -> None:
    asyncio.run(_assert_service_reuses_existing_english_for_same_file_hash(tmp_path))


async def _assert_service_reuses_existing_english_for_same_file_hash(tmp_path: Path) -> None:
    translator = FakeTranslator()
    service = BotTranslationService(
        translator_factory=lambda: translator,
        limits=BotUsageLimits(min_seconds_between_jobs=0),
    )
    first_source = tmp_path / "lecture.docx"
    second_source = tmp_path / "copy.docx"
    first_source.write_bytes(b"same docx")
    second_source.write_bytes(b"same docx")

    first = await service.translate_english(
        chat_id=42,
        source_path=first_source,
        output_dir=tmp_path / "first",
        source_loader=fake_loader,
    )
    second = await service.translate_english(
        chat_id=42,
        source_path=second_source,
        output_dir=tmp_path / "second",
        source_loader=fake_loader,
    )

    assert first.job_id == second.job_id
    assert first.pdf_path == second.pdf_path
    assert translator.english_calls == 1


def test_service_rejects_source_over_word_limit(tmp_path: Path) -> None:
    asyncio.run(_assert_service_rejects_source_over_word_limit(tmp_path))


async def _assert_service_rejects_source_over_word_limit(tmp_path: Path) -> None:
    translator = FakeTranslator()
    service = BotTranslationService(
        translator_factory=lambda: translator,
        limits=BotUsageLimits(max_source_words=2, min_seconds_between_jobs=0),
    )
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    def large_loader(path: Path) -> SourceDocument:
        return SourceDocument(title=path.stem, text="one two three")

    with pytest.raises(SourceTooLargeError):
        await service.translate_english(
            chat_id=42,
            source_path=source_path,
            output_dir=tmp_path,
            source_loader=large_loader,
        )

    assert translator.english_calls == 0
