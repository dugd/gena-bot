from pathlib import Path

from gena_bot.transcript import (
    TranscriptDocument,
    TranscriptSegment,
    is_human_time_label,
    parse_timestamp,
    parse_transcript_docx,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SOURCE_DOCX = FIXTURES_DIR / "4. Muscle structure and functioning.docx"


def test_parses_timestamp() -> None:
    timestamp = parse_timestamp("1:03")

    assert timestamp is not None
    assert timestamp.raw == "1:03"
    assert timestamp.seconds == 63
    assert timestamp.normalized == "1:03"


def test_parses_hour_timestamp() -> None:
    timestamp = parse_timestamp("1:02:03")

    assert timestamp is not None
    assert timestamp.seconds == 3723
    assert timestamp.normalized == "1:02:03"


def test_detects_human_time_labels() -> None:
    assert is_human_time_label("9 секунд")
    assert is_human_time_label("1 минута 3 секунды")
    assert is_human_time_label("3 минуты")
    assert not is_human_time_label("Cześć. W tym materiale")


def test_parses_source_docx_into_clean_timestamped_segments() -> None:
    document = parse_transcript_docx(SOURCE_DOCX)

    assert isinstance(document, TranscriptDocument)
    assert len(document.segments) == 219
    assert document.segments[0] == TranscriptSegment(
        timestamp=parse_timestamp("0:00"),
        text=(
            "Cześć. W tym materiale zajmiemy się tematem, który chyba automatycznie "
            "każdemu kojarzy się od razu właśnie z treningiem i z aktywnością fizyczną."
        ),
    )
    assert document.segments[1].timestamp == parse_timestamp("0:09")
    assert document.segments[1].text == (
        "Omówimy sobie jak zbudowane są oraz w jaki sposób funkcjonują nasze mięśnie."
    )
    assert document.segments[-1].timestamp == parse_timestamp("29:09")
    assert document.segments[-1].text == "W tej prezentacji to już wszystko."


def test_document_text_contains_only_clean_segment_text() -> None:
    document = parse_transcript_docx(SOURCE_DOCX)

    assert document.text.startswith("Cześć. W tym materiale")
    assert "9 секунд" not in document.text
    assert " Omówimy sobie jak zbudowane są" in document.text


def test_document_sentences_returns_clean_sentence_list() -> None:
    document = TranscriptDocument(
        segments=[
            TranscriptSegment(text="Pierwsze zdanie. Drugie zdanie!"),
            TranscriptSegment(text="Trzecie zdanie? Czwarte zdanie."),
        ]
    )

    assert document.sentences == [
        "Pierwsze zdanie.",
        "Drugie zdanie!",
        "Trzecie zdanie?",
        "Czwarte zdanie.",
    ]
