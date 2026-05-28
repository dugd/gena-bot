from pathlib import Path

import pytest

from gena_bot.translation import (
    SourceDocument,
    TranslatedDocument,
    TranslationValidationError,
    output_pdf_path,
    parse_generated_paragraphs,
    translate_transcript,
    validate_english_translation,
    validate_ukrainian_translation,
)
from gena_bot.transcript import TranscriptDocument, TranscriptSegment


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
    assert result.warnings == []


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


def test_source_document_exposes_block_and_line_text() -> None:
    source = SourceDocument(
        title="Example",
        text="Pierwsze zdanie. Drugie zdanie.",
        sentences=["Pierwsze zdanie.", "Drugie zdanie."],
    )

    assert source.text == "Pierwsze zdanie. Drugie zdanie."
    assert source.line_text == "Pierwsze zdanie.\nDrugie zdanie."


def test_source_document_line_text_falls_back_to_text() -> None:
    source = SourceDocument(title="Example", text="Pierwsze zdanie. Drugie zdanie.")

    assert source.line_text == source.text


def test_source_document_can_use_transcript_document_views() -> None:
    transcript = TranscriptDocument(
        segments=[
            TranscriptSegment(text="Pierwsze zdanie. Drugie zdanie."),
        ]
    )
    source = SourceDocument(
        title="Example",
        text=transcript.text,
        sentences=transcript.sentences,
    )

    assert source.text == "Pierwsze zdanie. Drugie zdanie."
    assert source.line_text == "Pierwsze zdanie.\nDrugie zdanie."


def test_ukrainian_validation_warns_on_mismatched_paragraph_count() -> None:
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

    warnings = validate_ukrainian_translation(english, ukrainian)

    assert len(warnings) == 1
    assert "paragraph count differs" in warnings[0].message


def test_number_validation_accepts_decimal_separator_changes() -> None:
    source = SourceDocument(title="Example", text="Wartość wynosi 1,39 i 1,40.")
    english = TranslatedDocument(
        title="Example",
        language="en",
        paragraphs=["The value is 1.39 and 1.4."],
    )

    assert validate_english_translation(source, english) == []


def test_number_validation_warns_without_blocking() -> None:
    source = SourceDocument(title="Example", text="Wartość wynosi 1,39 i 42.")
    english = TranslatedDocument(
        title="Example",
        language="en",
        paragraphs=["The value is 1.39."],
    )

    warnings = validate_english_translation(source, english)

    assert len(warnings) == 1
    assert "42" in warnings[0].message


def test_empty_output_still_fails() -> None:
    source = SourceDocument(title="Example", text="Tekst.")
    english = TranslatedDocument(title="Example", language="en", paragraphs=[])

    with pytest.raises(TranslationValidationError):
        validate_english_translation(source, english)


def test_output_pdf_path_uses_language_suffix() -> None:
    path = output_pdf_path(
        Path("inputs/lecture.docx"),
        language_suffix="EN",
        output_dir=Path("results"),
    )

    assert path == Path("results/lecture_EN.pdf")
