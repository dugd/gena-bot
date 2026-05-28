from pathlib import Path

import pytest

from gena_bot.translation import (
    SourceDocument,
    TranslatedDocument,
    TranslationValidationError,
    output_pdf_path,
    parse_generated_paragraphs,
    translate_transcript,
    validate_ukrainian_translation,
)


def test_translate_transcript_builds_english_canonical_then_ukrainian() -> None:
    source = SourceDocument(
        title="Example",
        text="Pierwszy temat bez liczb. Drugi temat.",
    )

    class FakeTranslator:
        def translate_to_english(self, source: SourceDocument) -> TranslatedDocument:
            return TranslatedDocument(
                title=source.title,
                language="en",
                paragraphs=["First topic without numbers. Second topic."],
            )

        def translate_english_to_ukrainian(
            self,
            english: TranslatedDocument,
        ) -> TranslatedDocument:
            return TranslatedDocument(
                title=english.title,
                language="uk",
                paragraphs=["Перша тема без чисел. Друга тема."],
            )

    result = translate_transcript(source, translator=FakeTranslator())

    assert result.english.language == "en"
    assert result.english.paragraphs == ["First topic without numbers. Second topic."]
    assert result.ukrainian is not None
    assert result.ukrainian.language == "uk"


def test_translate_transcript_can_skip_ukrainian() -> None:
    source = SourceDocument(title="Example", text="Tekst.")

    class FakeTranslator:
        def translate_to_english(self, source: SourceDocument) -> TranslatedDocument:
            return TranslatedDocument(
                title=source.title,
                language="en",
                paragraphs=["Text."],
            )

        def translate_english_to_ukrainian(
            self,
            english: TranslatedDocument,
        ) -> TranslatedDocument:
            raise AssertionError("Ukrainian translation should not run")

    result = translate_transcript(
        source,
        translator=FakeTranslator(),
        include_ukrainian=False,
    )

    assert result.ukrainian is None


def test_parse_generated_paragraphs_uses_blank_lines() -> None:
    paragraphs = parse_generated_paragraphs("First line\ncontinued.\n\nSecond paragraph.")

    assert paragraphs == ["First line continued.", "Second paragraph."]


def test_ukrainian_validation_requires_matching_paragraph_count() -> None:
    english = TranslatedDocument(
        title="Example",
        language="en",
        paragraphs=["One.", "Two."],
    )
    ukrainian = TranslatedDocument(
        title="Example",
        language="uk",
        paragraphs=["Один. Два."],
    )

    with pytest.raises(TranslationValidationError):
        validate_ukrainian_translation(english, ukrainian)


def test_output_pdf_path_uses_language_suffix() -> None:
    path = output_pdf_path(
        Path("inputs/lecture.docx"),
        language_suffix="EN",
        output_dir=Path("results"),
    )

    assert path == Path("results/lecture_EN.pdf")
