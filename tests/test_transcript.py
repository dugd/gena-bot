from pathlib import Path

from gena_bot.transcript import (
    TranscriptDocument,
    TranscriptSegment,
    _is_human_time_label,
    parse_paragraph,
    parse_timestamp,
    parse_transcript_docx,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SOURCE_DOCX_MULTILINE = FIXTURES_DIR / "4. Muscle structure and functioning.docx"
SOURCE_DOCX_ONELINE = (
    FIXTURES_DIR / "2_8. Anatomy of the lower limb - hip and thigh.docx"
)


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
    assert _is_human_time_label("9 секунд")
    assert _is_human_time_label("1 минута 3 секунды")
    assert _is_human_time_label("3 минуты")
    assert not _is_human_time_label("Cześć. W tym materiale")


def test_parse_paragraph_with_various_formats() -> None:
    res1 = parse_paragraph("(00:00)Cześć, w tej prezentacji")
    assert res1 is not None
    assert res1[0] == "Cześć, w tej prezentacji"
    assert res1[1].raw == "00:00"

    res2 = parse_paragraph("[01:02:15]   Cześć, w tej prezentacji")
    assert res2 is not None
    assert res2[0] == "Cześć, w tej prezentacji"
    assert res2[1].raw == "01:02:15"

    res3 = parse_paragraph("12:34 Cześć, w tej prezentacji")
    assert res3 is not None
    assert res3[0] == "Cześć, w tej prezentacji"
    assert res3[1].raw == "12:34"

    res4 = parse_paragraph("(00:09)")
    assert res4 is not None
    assert res4[0] == ""
    assert res4[1].raw == "00:09"

    res5 = parse_paragraph("Just without time.")
    assert res5 is None


def test_parses_source_docx_into_clean_timestamped_segments() -> None:
    document = parse_transcript_docx(SOURCE_DOCX_MULTILINE)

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


def test_parses_oneline_source_docx_correctly() -> None:
    document = parse_transcript_docx(SOURCE_DOCX_ONELINE)

    assert isinstance(document, TranscriptDocument)
    assert len(document.segments) == 580

    assert document.segments[0].timestamp == parse_timestamp("00:00")
    assert document.segments[0].text.startswith("Cześć, w tej prezentacji zajmiemy się")

    assert document.segments[1].timestamp == parse_timestamp("00:09")
    assert document.segments[1].text.startswith("Podudzie będzie poruszone")


def test_document_text_contains_only_clean_segment_text() -> None:
    document_multiline = parse_transcript_docx(SOURCE_DOCX_MULTILINE)
    assert document_multiline.text.startswith("Cześć. W tym materiale")
    assert "9 секунд" not in document_multiline.text
    assert " Omówimy sobie jak zbudowane są" in document_multiline.text

    document_oneline = parse_transcript_docx(SOURCE_DOCX_ONELINE)
    assert "(00:00)" not in document_oneline.text
    assert "(00:09)" not in document_oneline.text
    assert document_oneline.text.startswith("Cześć, w tej prezentacji")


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
