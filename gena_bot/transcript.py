from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from gena_bot.docx_reader import DocxParagraph, read_docx_paragraphs

TIMESTAMP_PATTERN = re.compile(
    r"^(?:(?P<hours>\d{1,2}):)?(?P<minutes>\d{1,2}):(?P<seconds>\d{2})$"
)
HUMAN_TIME_PATTERN = re.compile(
    r"^\d+\s+(?:минута|минуты|минут)\b(?:\s+\d+\s+(?:секунда|секунды|секунд)\b)?$"
    r"|^\d+\s+(?:секунда|секунды|секунд)\b$"
)
SENTENCE_PATTERNS = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TranscriptTimestamp:
    raw: str
    seconds: int

    @property
    def normalized(self) -> str:
        hours, remainder = divmod(self.seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours}:{minutes:02}:{seconds:02}"
        return f"{minutes}:{seconds:02}"


@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    timestamp: TranscriptTimestamp | None = None

    @property
    def has_timestamp(self) -> bool:
        return self.timestamp is not None


@dataclass(frozen=True)
class TranscriptDocument:
    segments: list[TranscriptSegment]

    @property
    def text(self) -> str:
        """Plain text"""
        return " ".join(segment.text for segment in self.segments)

    @property
    def sentences(self) -> list[str]:
        """List of sentences from segments"""
        return SENTENCE_PATTERNS.split(self.text)

    @property
    def timestamped_segments(self) -> list[TranscriptSegment]:
        return [segment for segment in self.segments if segment.has_timestamp]


def parse_transcript_docx(path: str | Path) -> TranscriptDocument:
    return parse_transcript_paragraphs(read_docx_paragraphs(path))


def parse_transcript_paragraphs(paragraphs: list[DocxParagraph]) -> TranscriptDocument:
    segments: list[TranscriptSegment] = []
    current_timestamp: TranscriptTimestamp | None = None
    current_parts: list[str] = []

    for paragraph in paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue

        timestamp = parse_timestamp(text)
        if timestamp:
            _append_segment(segments, current_parts, current_timestamp)
            current_timestamp = timestamp
            current_parts = []
            continue

        if is_human_time_label(text):
            continue

        current_parts.append(text)

    _append_segment(segments, current_parts, current_timestamp)
    return TranscriptDocument(segments=segments)


def parse_timestamp(value: str) -> TranscriptTimestamp | None:
    match = TIMESTAMP_PATTERN.match(value.strip())
    if not match:
        return None

    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes"))
    seconds = int(match.group("seconds"))
    total_seconds = hours * 3600 + minutes * 60 + seconds
    return TranscriptTimestamp(raw=value.strip(), seconds=total_seconds)


def is_human_time_label(value: str) -> bool:
    return bool(HUMAN_TIME_PATTERN.match(value.strip()))


def _append_segment(
    segments: list[TranscriptSegment],
    parts: list[str],
    timestamp: TranscriptTimestamp | None,
) -> None:
    text = " ".join(parts).strip()
    if text:
        segments.append(TranscriptSegment(timestamp=timestamp, text=text))
