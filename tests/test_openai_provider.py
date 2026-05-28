from gena_bot.openai_provider import (
    build_english_input,
    build_english_instructions,
    build_ukrainian_input,
    build_ukrainian_instructions,
)
from gena_bot.translation import SourceDocument, TranslatedDocument


def test_english_prompt_requires_complete_canonical_translation() -> None:
    instructions = build_english_instructions()

    assert "Translate the full transcript completely" in instructions
    assert "Do not summarize, compress, shorten, or omit details" in instructions
    assert "Preserve all examples, numbers, definitions" in instructions
    assert "Remove timestamps" in instructions
    assert "Return only the final English text" in instructions


def test_ukrainian_prompt_preserves_english_paragraph_structure() -> None:
    instructions = build_ukrainian_instructions()

    assert "same number of paragraphs" in instructions
    assert "same order" in instructions
    assert "Do not summarize, compress, shorten, or omit details" in instructions
    assert "Return only the final Ukrainian text" in instructions


def test_english_input_contains_clean_source_transcript() -> None:
    source = SourceDocument(
        title="Example",
        text="Cześć. Tekst źródłowy.",
        sentences=["Cześć.", "Tekst źródłowy."],
    )

    prompt = build_english_input(source)

    assert "DOCUMENT_TITLE:\nExample" in prompt
    assert "SOURCE_TRANSCRIPT_SENTENCES:\nCześć.\nTekst źródłowy." in prompt


def test_ukrainian_input_uses_english_canonical_text() -> None:
    english = TranslatedDocument(
        title="Example",
        language="en",
        paragraphs=["First paragraph.", "Second paragraph."],
    )

    prompt = build_ukrainian_input(english)

    assert "ENGLISH_CANONICAL_TEXT:" in prompt
    assert "First paragraph.\n\nSecond paragraph." in prompt
