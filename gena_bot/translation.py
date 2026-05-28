from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from gena_bot.transcript import parse_transcript_docx

DEFAULT_ENGLISH_MODEL = "gpt-5.5"
DEFAULT_UKRAINIAN_MODEL = "gpt-5.4-mini"


class TranslationValidationError(ValueError):
    """Raised when generated text fails basic pipeline validation."""


@dataclass(frozen=True)
class SourceDocument:
    title: str
    text: str


@dataclass(frozen=True)
class TranslatedDocument:
    title: str
    language: str
    paragraphs: list[str]

    @property
    def text(self) -> str:
        return "\n\n".join(self.paragraphs)


@dataclass(frozen=True)
class TranslationResult:
    english: TranslatedDocument
    ukrainian: TranslatedDocument | None = None


class CanonicalTranslator(Protocol):
    def translate_to_english(self, source: SourceDocument) -> TranslatedDocument: ...

    def translate_english_to_ukrainian(
        self,
        english: TranslatedDocument,
    ) -> TranslatedDocument: ...


def load_source_document(path: str | Path) -> SourceDocument:
    document_path = Path(path)
    transcript = parse_transcript_docx(document_path)
    return SourceDocument(title=document_path.stem, text=transcript.text)


def translate_transcript(
    source: SourceDocument,
    *,
    translator: CanonicalTranslator,
    include_ukrainian: bool = True,
) -> TranslationResult:
    english = translator.translate_to_english(source)
    validate_english_translation(source, english)

    ukrainian = None
    if include_ukrainian:
        ukrainian = translator.translate_english_to_ukrainian(english)
        validate_ukrainian_translation(english, ukrainian)

    return TranslationResult(english=english, ukrainian=ukrainian)


def parse_generated_paragraphs(text: str) -> list[str]:
    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        paragraph = _clean_paragraph(block)
        if paragraph:
            paragraphs.append(paragraph)
    return paragraphs


def validate_english_translation(
    source: SourceDocument,
    document: TranslatedDocument,
) -> None:
    _validate_common(document)
    _validate_no_timestamps(document)
    _validate_numbers_preserved(source.text, document.text)


def validate_ukrainian_translation(
    english: TranslatedDocument,
    ukrainian: TranslatedDocument,
) -> None:
    _validate_common(ukrainian)
    _validate_no_timestamps(ukrainian)
    if len(ukrainian.paragraphs) != len(english.paragraphs):
        raise TranslationValidationError(
            "Ukrainian translation must preserve English paragraph count"
        )
    _validate_numbers_preserved(english.text, ukrainian.text)


def output_pdf_path(
    source_path: str | Path,
    *,
    language_suffix: str,
    output_dir: str | Path | None = None,
) -> Path:
    source = Path(source_path)
    directory = Path(output_dir) if output_dir else source.parent
    return directory / f"{source.stem}_{language_suffix}.pdf"


def _validate_common(document: TranslatedDocument) -> None:
    if not document.paragraphs:
        raise TranslationValidationError("Translation output is empty")
    if not document.text.strip():
        raise TranslationValidationError("Translation text is empty")
    if _contains_internal_marker(document.text):
        raise TranslationValidationError("Translation output contains internal markers")


def _validate_no_timestamps(document: TranslatedDocument) -> None:
    if re.search(r"\b(?:(?:\d{1,2}:)?\d{1,2}:\d{2})\b", document.text):
        raise TranslationValidationError("Translation output contains timestamps")


def _validate_numbers_preserved(source_text: str, output_text: str) -> None:
    source_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", source_text))
    output_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", output_text))
    missing = sorted(source_numbers - output_numbers)
    if missing:
        sample = ", ".join(missing[:5])
        raise TranslationValidationError(
            f"Translation output is missing source numbers: {sample}"
        )


def _contains_internal_marker(text: str) -> bool:
    return bool(re.search(r"\b(?:PARAGRAPH_ID|P\d{3,}|<p\d+>)\b", text, re.IGNORECASE))


def _clean_paragraph(value: str) -> str:
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()
