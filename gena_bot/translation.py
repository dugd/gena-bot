from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from gena_bot.transcript import (
    TranscriptDocument,
    TranscriptSegment,
    parse_transcript_docx,
)

DEFAULT_MAX_MAIN_WORDS = 30_000
DEFAULT_OVERLAP_WORDS = 1_000


class TranslationError(Exception):
    """Raised when transcript translation cannot be completed."""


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
class SegmentRef:
    number: int
    segment: TranscriptSegment


@dataclass(frozen=True)
class TranslationChunk:
    index: int
    previous_context: list[SegmentRef]
    main_segments: list[SegmentRef]
    next_context: list[SegmentRef]

    @property
    def label(self) -> str:
        return f"chunk {self.index}"

    @property
    def main_text(self) -> str:
        return render_segment_refs(self.main_segments)


@dataclass(frozen=True)
class ChunkTranslation:
    paragraphs: list[str]
    merge_with_previous: str | None = None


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
        last_output_paragraph: str | None,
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
            last_output_paragraph=paragraphs[-1] if paragraphs else None,
        )
        if result.merge_with_previous:
            if not paragraphs:
                raise TranslationError(
                    "First chunk cannot merge with a previous paragraph"
                )
            paragraphs[-1] = _clean_paragraph(result.merge_with_previous)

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

    refs = [
        SegmentRef(number=index, segment=segment)
        for index, segment in enumerate(transcript.segments, start=1)
    ]
    if not refs:
        return []

    chunks: list[TranslationChunk] = []
    start = 0
    while start < len(refs):
        end = _find_chunk_end(refs, start, max_main_words)
        chunks.append(
            TranslationChunk(
                index=len(chunks) + 1,
                previous_context=_collect_overlap(
                    refs[:start],
                    overlap_words=overlap_words,
                    from_end=True,
                ),
                main_segments=refs[start:end],
                next_context=_collect_overlap(
                    refs[end:],
                    overlap_words=overlap_words,
                    from_end=False,
                ),
            )
        )
        start = end

    return chunks


def render_segment_refs(refs: list[SegmentRef]) -> str:
    lines: list[str] = []
    for ref in refs:
        timestamp = (
            ref.segment.timestamp.normalized if ref.segment.timestamp else "none"
        )
        lines.append(
            f'<seg id="{ref.number}" timestamp="{timestamp}">{ref.segment.text}</seg>'
        )
    return "\n".join(lines)


def _find_chunk_end(refs: list[SegmentRef], start: int, max_words: int) -> int:
    end = start
    words = 0
    while end < len(refs):
        segment_words = _word_count(refs[end].segment.text)
        if end > start and words + segment_words > max_words:
            break
        words += segment_words
        end += 1
    return end


def _collect_overlap(
    refs: list[SegmentRef],
    *,
    overlap_words: int,
    from_end: bool,
) -> list[SegmentRef]:
    if overlap_words == 0 or not refs:
        return []

    selected: list[SegmentRef] = []
    words = 0
    iterable = reversed(refs) if from_end else iter(refs)
    for ref in iterable:
        selected.append(ref)
        words += _word_count(ref.segment.text)
        if words >= overlap_words:
            break

    if from_end:
        selected.reverse()
    return selected


def _word_count(value: str) -> int:
    return len(re.findall(r"\S+", value))


def _clean_paragraph(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
