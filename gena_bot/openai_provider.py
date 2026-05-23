from __future__ import annotations

import re

from openai import OpenAI

from gena_bot.translation import ChunkTranslation, TranslationChunk

DEFAULT_OPENAI_MODEL = "gpt-4o"
DEFAULT_MAX_OUTPUT_TOKENS = 5_000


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
    ) -> ChunkTranslation:
        response = self.client.responses.create(
            model=self.model,
            instructions=_build_instructions(target_language),
            input=_build_chunk_input(
                chunk=chunk,
                title=title,
                target_language=target_language,
            ),
            max_output_tokens=self.max_output_tokens,
        )

        return ChunkTranslation(paragraphs=_parse_paragraphs(response.output_text))


def _build_instructions(target_language: str) -> str:
    return f"""
You are a professional translator. You translate Polish sports lecture transcripts into {target_language} in a reader-friendly format.

- Translate the material literally and completely.
- DO NOT condense, shorten, or omit text.
- Do not summarize, omit, add, or explain content.
- Break the source text into readable paragraphs.
- Return only translated text.
- Do not use Markdown.
- Always separate paragraphs with one blank line.

Use OVERLAP_BEFORE and OVERLAP_AFTER *only* as neighboring context for terms and references.
Translate *only* MAIN_TEXT.
""".strip()


def _build_chunk_input(
    *,
    chunk: TranslationChunk,
    title: str,
    target_language: str,
) -> str:
    overlap_before = chunk.overlap_before or "None"
    overlap_after = chunk.overlap_after or "None"

    return f"""
DOCUMENT_TITLE:
{title}

TARGET_LANGUAGE:
{target_language}

OVERLAP_BEFORE:
{overlap_before}

MAIN_TEXT:
{chunk.main_text}

OVERLAP_AFTER:
{overlap_after}
""".strip()


def _parse_paragraphs(text: str) -> list[str]:
    return [
        " ".join(line.strip() for line in block.splitlines() if line.strip())
        for block in re.split(r"\n\s*\n", text)
        if block.strip()
    ]
