from gena_bot.transcript import TranscriptDocument, TranscriptSegment, parse_timestamp
from gena_bot.translation import (
    ChunkTranslation,
    SourceDocument,
    TranslationChunk,
    create_translation_chunks,
    translate_document,
)


def _segment(text: str, timestamp: str | None = None) -> TranscriptSegment:
    return TranscriptSegment(
        text=text,
        timestamp=parse_timestamp(timestamp) if timestamp else None,
    )


def test_chunks_use_segment_boundaries_with_context_overlap() -> None:
    transcript = TranscriptDocument(
        segments=[
            _segment("One two three.", "0:00"),
            _segment("Four five six.", "0:03"),
            _segment("Seven eight nine.", "0:06"),
            _segment("Ten eleven twelve.", "0:09"),
        ]
    )

    chunks = create_translation_chunks(
        transcript,
        max_main_words=6,
        overlap_words=3,
    )

    assert len(chunks) == 2
    assert chunks[0].main_text == "One two three. Four five six."
    assert chunks[0].overlap_before == ""
    assert chunks[0].overlap_after == "Seven eight nine."
    assert chunks[1].main_text == "Seven eight nine. Ten eleven twelve."
    assert chunks[1].overlap_before == "Four five six."
    assert chunks[1].overlap_after == ""


def test_translate_document_collects_plain_text_paragraphs() -> None:
    transcript = TranscriptDocument(
        segments=[
            _segment("Idea starts.", "0:00"),
            _segment("Idea continues.", "0:05"),
            _segment("Second idea.", "0:10"),
        ]
    )

    class FakeTranslator:
        def translate_chunk(
            self,
            *,
            chunk: TranslationChunk,
            title: str,
            target_language: str,
        ) -> ChunkTranslation:
            if chunk.index == 1:
                return ChunkTranslation(paragraphs=["Idea starts."])
            return ChunkTranslation(paragraphs=["Idea continues.", "Second idea."])

    source = SourceDocument(title="Example", transcript=transcript)

    document = translate_document(
        source,
        target_language="en",
        translator=FakeTranslator(),
        max_main_words=4,
        overlap_words=2,
    )

    assert document.paragraphs == [
        "Idea starts.",
        "Idea continues.",
        "Second idea.",
    ]
