from gena_bot.openai_provider import _build_chunk_input, _build_instructions
from gena_bot.transcript import TranscriptDocument, TranscriptSegment, parse_timestamp
from gena_bot.translation import create_translation_chunks


def test_prompt_declares_boundary_ownership_rules() -> None:
    instructions = _build_instructions("en")

    assert "Translate only information contained in MAIN_TEXT" in instructions
    assert "NEXT_CONTEXT is context only" in instructions
    assert "merge_with_previous" in instructions


def test_chunk_input_contains_last_output_and_context_sections() -> None:
    transcript = TranscriptDocument(
        segments=[
            TranscriptSegment(text="previous", timestamp=parse_timestamp("0:00")),
            TranscriptSegment(text="main", timestamp=parse_timestamp("0:05")),
            TranscriptSegment(text="next", timestamp=parse_timestamp("0:10")),
        ]
    )
    chunk = create_translation_chunks(transcript, max_main_words=1, overlap_words=1)[1]

    prompt = _build_chunk_input(
        chunk=chunk,
        title="Example",
        target_language="en",
        last_output_paragraph="Previous paragraph.",
    )

    assert "LAST_OUTPUT_PARAGRAPH:\nPrevious paragraph." in prompt
    assert "PREVIOUS_CONTEXT:" in prompt
    assert "MAIN_TEXT:" in prompt
    assert "NEXT_CONTEXT:" in prompt
    assert '<seg id="2" timestamp="0:05">main</seg>' in prompt
