from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from gena_bot.transcript import parse_transcript_docx

DEFAULT_ENGLISH_MODEL = "gpt-5.5"
DEFAULT_UKRAINIAN_MODEL = "gpt-5.4-mini"
NUMBER_PATTERN = re.compile(r"\d+(?:[.,]\d+)*")


class TranslationValidationError(ValueError):
    """Raised when generated text is unusable."""


@dataclass(frozen=True)
class TranslationWarning:
    language: str
    message: str


@dataclass(frozen=True)
class SourceDocument:
    title: str
    text: str
    sentences: list[str] | None = None

    @property
    def line_text(self) -> str:
        if self.sentences is None:
            return self.text
        return "\n".join(sentence for sentence in self.sentences if sentence.strip())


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
    warnings: list[TranslationWarning] | None = None


class CanonicalTranslator(Protocol):
    def translate_to_english(self, source: SourceDocument) -> TranslatedDocument: ...

    def translate_english_to_ukrainian(
        self,
        english: TranslatedDocument,
    ) -> TranslatedDocument: ...


def load_source_document(path: str | Path) -> SourceDocument:
    document_path = Path(path)
    transcript = parse_transcript_docx(document_path)
    return SourceDocument(
        title=document_path.stem,
        text=transcript.text,
        sentences=transcript.sentences,
    )


def translate_transcript(
    source: SourceDocument,
    *,
    translator: CanonicalTranslator,
    include_ukrainian: bool = True,
) -> TranslationResult:
    english = translator.translate_to_english(source)
    warnings = validate_english_translation(source, english)

    ukrainian = None
    if include_ukrainian:
        ukrainian = translator.translate_english_to_ukrainian(english)
        warnings.extend(validate_ukrainian_translation(english, ukrainian))

    return TranslationResult(
        english=english,
        ukrainian=ukrainian,
        warnings=warnings,
    )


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
) -> list[TranslationWarning]:
    _validate_required_output(document)
    warnings: list[TranslationWarning] = []
    warnings.extend(_warn_internal_markers(document))
    warnings.extend(_warn_timestamps(document))
    warnings.extend(_warn_missing_numbers(source.text, document.text, document.language))
    return warnings


def validate_ukrainian_translation(
    english: TranslatedDocument,
    ukrainian: TranslatedDocument,
) -> list[TranslationWarning]:
    _validate_required_output(ukrainian)
    warnings: list[TranslationWarning] = []
    warnings.extend(_warn_internal_markers(ukrainian))
    warnings.extend(_warn_timestamps(ukrainian))
    if len(ukrainian.paragraphs) != len(english.paragraphs):
        warnings.append(
            TranslationWarning(
                language=ukrainian.language,
                message=(
                    "Ukrainian translation paragraph count differs from English "
                    f"({len(ukrainian.paragraphs)} vs {len(english.paragraphs)})"
                ),
            )
        )
    warnings.extend(_warn_missing_numbers(english.text, ukrainian.text, ukrainian.language))
    return warnings


def output_pdf_path(
    source_path: str | Path,
    *,
    language_suffix: str,
    output_dir: str | Path | None = None,
) -> Path:
    source = Path(source_path)
    directory = Path(output_dir) if output_dir else source.parent
    return directory / f"{source.stem}_{language_suffix}.pdf"


def _validate_required_output(document: TranslatedDocument) -> None:
    if not document.paragraphs:
        raise TranslationValidationError("Translation output is empty")
    if not document.text.strip():
        raise TranslationValidationError("Translation text is empty")


def _warn_internal_markers(document: TranslatedDocument) -> list[TranslationWarning]:
    if _contains_internal_marker(document.text):
        return [
            TranslationWarning(
                language=document.language,
                message="Translation output contains internal markers",
            )
        ]
    return []


def _warn_timestamps(document: TranslatedDocument) -> list[TranslationWarning]:
    if re.search(r"\b(?:(?:\d{1,2}:)?\d{1,2}:\d{2})\b", document.text):
        return [
            TranslationWarning(
                language=document.language,
                message="Translation output contains timestamps",
            )
        ]
    return []


def _warn_missing_numbers(
    source_text: str,
    output_text: str,
    language: str,
) -> list[TranslationWarning]:
    source_numbers = _extract_numbers(source_text)
    output_numbers = _extract_numbers(output_text)
    missing = sorted(
        original
        for normalized, original in source_numbers.items()
        if normalized not in output_numbers
    )
    if missing:
        sample = ", ".join(missing[:5])
        return [
            TranslationWarning(
                language=language,
                message=f"Translation output may be missing source numbers: {sample}",
            )
        ]
    return []


def _extract_numbers(text: str) -> dict[str, str]:
    numbers: dict[str, str] = {}
    for match in NUMBER_PATTERN.finditer(text):
        original = match.group(0)
        numbers.setdefault(_normalize_number(original), original)
    return numbers


def _normalize_number(value: str) -> str:
    normalized = value.replace(",", ".")
    if "." not in normalized:
        return normalized.lstrip("0") or "0"

    whole, *fraction_parts = normalized.split(".")
    fraction = "".join(fraction_parts).rstrip("0")
    whole = whole.lstrip("0") or "0"
    if not fraction:
        return whole
    return f"{whole}.{fraction}"


def _contains_internal_marker(text: str) -> bool:
    return bool(re.search(r"\b(?:PARAGRAPH_ID|P\d{3,}|<p\d+>)\b", text, re.IGNORECASE))


def _clean_paragraph(value: str) -> str:
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()
