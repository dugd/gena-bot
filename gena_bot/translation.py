from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Protocol

from gena_bot.transcript import (
    TranscriptDocument,
    TranscriptSegment,
    parse_transcript_docx,
)

DEFAULT_MAX_MAIN_WORDS = 700
DEFAULT_OVERLAP_WORDS = 50


@dataclass(frozen=True)
class SourceDocument:
    title: str
    transcript: TranscriptDocument

    @property
    def segments(self) -> list[TranscriptSegment]:
        return self.transcript.segments

    @property
    def text(self) -> str:
        return self.transcript.text


@dataclass(frozen=True)
class TranslationChunk:
    index: int
    main_text: str
    overlap_before: str
    overlap_after: str

    @property
    def label(self) -> str:
        return f"chunk {self.index}"


@dataclass(frozen=True)
class ChunkTranslation:
    paragraphs: list[str]


@dataclass(frozen=True)
class TranslatedDocument:
    title: str
    language: str
    paragraphs: list[str]

    @property
    def text(self) -> str:
        return "\n\n".join(self.paragraphs)


class ChunkTranslator(Protocol):
    def translate_chunk(
        self,
        *,
        chunk: TranslationChunk,
        title: str,
        target_language: str,
    ) -> ChunkTranslation: ...


def load_source_document(path: str | Path) -> SourceDocument:
    document_path = Path(path)
    return SourceDocument(
        title=document_path.stem,
        transcript=parse_transcript_docx(document_path),
    )


def translate_document(
    source: SourceDocument,
    *,
    target_language: str,
    translator: ChunkTranslator,
    max_main_words: int = DEFAULT_MAX_MAIN_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> TranslatedDocument:
    chunks = create_translation_chunks(
        source.transcript,
        max_main_words=max_main_words,
        overlap_words=overlap_words,
    )
    paragraphs: list[str] = []

    for chunk in chunks:
        result = translator.translate_chunk(
            chunk=chunk,
            title=source.title,
            target_language=target_language,
        )
        paragraphs.extend(
            _clean_paragraph(paragraph) for paragraph in result.paragraphs
        )

    return TranslatedDocument(
        title=source.title,
        language=target_language,
        paragraphs=[paragraph for paragraph in paragraphs if paragraph],
    )


def create_translation_chunks(
    transcript: TranscriptDocument,
    *,
    max_main_words: int = DEFAULT_MAX_MAIN_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[TranslationChunk]:
    if max_main_words <= 0:
        raise ValueError("max_main_words must be positive")
    if overlap_words < 0:
        raise ValueError("overlap_words must not be negative")

    sentences = _split_sentences(_join_segments(transcript.segments))
    if not sentences:
        return []

    chunks: list[TranslationChunk] = []
    start = 0
    while start < len(sentences):
        end = _find_chunk_end(sentences, start, max_main_words)
        chunks.append(
            TranslationChunk(
                index=len(chunks) + 1,
                main_text=_join_text(sentences[start:end]),
                overlap_before=_join_text(
                    _collect_overlap(
                        sentences[:start],
                        overlap_words=overlap_words,
                        from_end=True,
                    )
                ),
                overlap_after=_join_text(
                    _collect_overlap(
                        sentences[end:],
                        overlap_words=overlap_words,
                        from_end=False,
                    )
                ),
            )
        )
        start = end

    return chunks


def _join_segments(segments: list[TranscriptSegment]) -> str:
    return _join_text(segment.text for segment in segments)


def _join_text(parts: Iterable[str]) -> str:
    return " ".join(part.strip() for part in parts if part.strip())


def _split_sentences(text: str) -> list[str]:
    normalized = _clean_paragraph(text)
    if not normalized:
        return []
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", normalized)
        if sentence.strip()
    ]


def _find_chunk_end(sentences: list[str], start: int, max_words: int) -> int:
    end = start
    words = 0
    while end < len(sentences):
        sentence_words = _word_count(sentences[end])
        if end > start and words + sentence_words > max_words:
            break
        words += sentence_words
        end += 1
    return end


def _collect_overlap(
    sentences: list[str],
    *,
    overlap_words: int,
    from_end: bool,
) -> list[str]:
    if overlap_words == 0 or not sentences:
        return []

    selected: list[str] = []
    words = 0
    iterable = reversed(sentences) if from_end else iter(sentences)
    for sentence in iterable:
        selected.append(sentence)
        words += _word_count(sentence)
        if words >= overlap_words:
            break

    if from_end:
        selected.reverse()
    return selected


def _word_count(value: str) -> int:
    return len(re.findall(r"\S+", value))


def _clean_paragraph(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
