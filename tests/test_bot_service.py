from pathlib import Path
import asyncio

import pytest

from gena_bot.bot.service import (
    BotTranslationService,
    BusyError,
    NoEnglishTranslationError,
)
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
    service = BotTranslationService(translator_factory=lambda: translator)
    source_path = tmp_path / "lecture.docx"
    source_path.write_bytes(b"docx")

    english = await service.translate_english(
        chat_id=42,
        source_path=source_path,
        output_dir=tmp_path,
        source_loader=fake_loader,
    )
    ukrainian = await service.translate_ukrainian(chat_id=42, output_dir=tmp_path)

    assert english.document.language == "en"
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
        await service.translate_ukrainian(chat_id=42, output_dir=tmp_path)


def test_service_allows_only_one_active_job(tmp_path: Path) -> None:
    asyncio.run(_assert_service_allows_only_one_active_job(tmp_path))


async def _assert_service_allows_only_one_active_job(tmp_path: Path) -> None:
    translator = FakeTranslator()
    translator.block_english = True
    service = BotTranslationService(translator_factory=lambda: translator)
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
