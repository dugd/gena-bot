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
            _segment("one two three", "0:00"),
            _segment("four five six", "0:03"),
            _segment("seven eight nine", "0:06"),
            _segment("ten eleven twelve", "0:09"),
        ]
    )

    chunks = create_translation_chunks(
        transcript,
        max_main_words=6,
        overlap_words=3,
    )

    assert len(chunks) == 2
    assert [ref.number for ref in chunks[0].main_segments] == [1, 2]
    assert [ref.number for ref in chunks[0].next_context] == [3]
    assert [ref.number for ref in chunks[1].previous_context] == [2]
    assert [ref.number for ref in chunks[1].main_segments] == [3, 4]


def test_translate_document_lets_next_chunk_merge_previous_paragraph() -> None:
    transcript = TranscriptDocument(
        segments=[
            _segment("idea starts", "0:00"),
            _segment("idea continues", "0:05"),
            _segment("second idea", "0:10"),
        ]
    )

    class FakeTranslator:
        def translate_chunk(
            self,
            *,
            chunk: TranslationChunk,
            title: str,
            target_language: str,
            last_output_paragraph: str | None,
        ) -> ChunkTranslation:
            if chunk.index == 1:
                return ChunkTranslation(paragraphs=["Idea starts."])
            assert last_output_paragraph == "Idea starts."
            return ChunkTranslation(
                merge_with_previous="Idea starts and continues.",
                paragraphs=["Second idea."],
            )

    source = SourceDocument(title="Example", transcript=transcript)

    document = translate_document(
        source,
        target_language="en",
        translator=FakeTranslator(),
        max_main_words=4,
        overlap_words=2,
    )

    assert document.paragraphs == [
        "Idea starts and continues.",
        "Second idea.",
    ]
