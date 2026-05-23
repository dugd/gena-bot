from __future__ import annotations

from openai import OpenAI
from pydantic import BaseModel, Field

from gena_bot.translation import (
    ChunkTranslation,
    TranslationChunk,
    render_segment_refs,
)

DEFAULT_OPENAI_MODEL = "gpt-4o"
DEFAULT_MAX_OUTPUT_TOKENS = 12_000


class ChunkTranslationResponse(BaseModel):
    merge_with_previous: str | None = Field(
        default=None,
        description=(
            "Replacement for the previous output paragraph when the beginning of "
            "MAIN_TEXT completes it. Null when no merge is needed."
        ),
    )
    paragraphs: list[str] = Field(
        default_factory=list,
        description="New semantic paragraphs translated only from MAIN_TEXT.",
    )


class OpenAITranslator:
    def __init__(
        self,
        *,
        model: str = DEFAULT_OPENAI_MODEL,
        client: OpenAI | None = None,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        self.model = model
        self.client = client or OpenAI()
        self.max_output_tokens = max_output_tokens

    def translate_chunk(
        self,
        *,
        chunk: TranslationChunk,
        title: str,
        target_language: str,
        last_output_paragraph: str | None,
    ) -> ChunkTranslation:
        response = self.client.responses.parse(
            model=self.model,
            instructions=_build_instructions(target_language),
            input=_build_chunk_input(
                chunk=chunk,
                title=title,
                target_language=target_language,
                last_output_paragraph=last_output_paragraph,
            ),
            text_format=ChunkTranslationResponse,
            max_output_tokens=self.max_output_tokens,
        )
        parsed = response.output_parsed
        if parsed is None:
            raise RuntimeError(
                "OpenAI response did not contain parsed translation output"
            )

        return ChunkTranslation(
            merge_with_previous=parsed.merge_with_previous,
            paragraphs=parsed.paragraphs,
        )


def _build_instructions(target_language: str) -> str:
    return f"""
You translate Polish sports lecture transcripts into {target_language}.

Return structured data only.
Do not summarize, omit, add, or explain content.
Do not preserve timestamps in translated paragraphs.
Do not use Markdown.
Use natural semantic paragraphs suitable for a PDF document.

Boundary rules:
- Translate only information contained in MAIN_TEXT.
- PREVIOUS_CONTEXT is context only. It may justify merge_with_previous.
- NEXT_CONTEXT is context only. Never translate facts that appear only there.
- If MAIN_TEXT starts by completing the previous semantic paragraph, return a
  full replacement in merge_with_previous and omit that same content from
  paragraphs.
- If MAIN_TEXT ends with a thought that continues into NEXT_CONTEXT, do not
  pull NEXT_CONTEXT content into the paragraph. Leave the continuation for the
  next request.
""".strip()


def _build_chunk_input(
    *,
    chunk: TranslationChunk,
    title: str,
    target_language: str,
    last_output_paragraph: str | None,
) -> str:
    last_paragraph = last_output_paragraph or "None"
    previous_context = render_segment_refs(chunk.previous_context) or "None"
    next_context = render_segment_refs(chunk.next_context) or "None"

    return f"""
DOCUMENT_TITLE:
{title}

TARGET_LANGUAGE:
{target_language}

CHUNK:
{chunk.label}

LAST_OUTPUT_PARAGRAPH:
{last_paragraph}

PREVIOUS_CONTEXT:
{previous_context}

MAIN_TEXT:
{chunk.main_text}

NEXT_CONTEXT:
{next_context}
""".strip()
