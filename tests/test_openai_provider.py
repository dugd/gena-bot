from gena_bot.openai_provider import (
    _build_chunk_input,
    _build_instructions,
    _parse_paragraphs,
)
from gena_bot.transcript import TranscriptDocument, TranscriptSegment, parse_timestamp
from gena_bot.translation import create_translation_chunks


def test_prompt_declares_boundary_ownership_rules() -> None:
    instructions = _build_instructions("en")

    assert "Translate the material literally and completely" in instructions
    assert "Translate *only* MAIN_TEXT" in instructions
    assert "OVERLAP_BEFORE and OVERLAP_AFTER" in instructions
    assert "Return only translated text" in instructions


def test_chunk_input_contains_main_text_and_overlap_without_timestamps() -> None:
    transcript = TranscriptDocument(
        segments=[
            TranscriptSegment(
                text="Previous sentence.", timestamp=parse_timestamp("0:00")
            ),
            TranscriptSegment(text="Main sentence.", timestamp=parse_timestamp("0:05")),
            TranscriptSegment(text="Next sentence.", timestamp=parse_timestamp("0:10")),
        ]
    )
    chunk = create_translation_chunks(transcript, max_main_words=2, overlap_words=2)[1]

    prompt = _build_chunk_input(
        chunk=chunk,
        title="Example",
        target_language="en",
    )

    assert "OVERLAP_BEFORE:\nPrevious sentence." in prompt
    assert "OVERLAP_AFTER:\nNext sentence." in prompt
    assert "MAIN_TEXT:" in prompt
    assert "Main sentence." in prompt
    assert "0:05" not in prompt


def test_parse_paragraphs_uses_blank_lines() -> None:
    paragraphs = _parse_paragraphs("First line\ncontinued.\n\nSecond paragraph.")

    assert paragraphs == ["First line continued.", "Second paragraph."]
