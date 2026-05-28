from __future__ import annotations

from openai import OpenAI

from gena_bot.translation import (
    DEFAULT_ENGLISH_MODEL,
    DEFAULT_UKRAINIAN_MODEL,
    SourceDocument,
    TranslatedDocument,
    parse_generated_paragraphs,
)

DEFAULT_MAX_OUTPUT_TOKENS = 15_000


class OpenAITranscriptTranslator:
    def __init__(
        self,
        *,
        english_model: str = DEFAULT_ENGLISH_MODEL,
        ukrainian_model: str = DEFAULT_UKRAINIAN_MODEL,
        client: OpenAI | None = None,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        self.english_model = english_model
        self.ukrainian_model = ukrainian_model
        self.client = client or OpenAI()
        self.max_output_tokens = max_output_tokens

    def translate_to_english(self, source: SourceDocument) -> TranslatedDocument:
        response = self.client.responses.create(
            model=self.english_model,
            instructions=build_english_instructions(),
            input=build_english_input(source),
            max_output_tokens=self.max_output_tokens,
        )
        return TranslatedDocument(
            title=source.title,
            language="en",
            paragraphs=parse_generated_paragraphs(response.output_text),
        )

    def translate_english_to_ukrainian(
        self,
        english: TranslatedDocument,
    ) -> TranslatedDocument:
        response = self.client.responses.create(
            model=self.ukrainian_model,
            instructions=build_ukrainian_instructions(),
            input=build_ukrainian_input(english),
            max_output_tokens=self.max_output_tokens,
        )
        return TranslatedDocument(
            title=english.title,
            language="uk",
            paragraphs=parse_generated_paragraphs(response.output_text),
        )


def build_english_instructions() -> str:
    return """
You translate Polish lecture transcripts into clean professional English.

Requirements:
- Translate the full transcript completely.
- Do not summarize, compress, shorten, or omit details.
- Preserve all examples, numbers, definitions, formulas, warnings, practical recommendations, and technical terms.
- Reconstruct broken sentences and remove only obvious transcription artifacts.
- Remove timestamps, repeated timestamp labels, filler noise, and transcription segment breaks.
- Create logical paragraphs of 3-5 sentences when possible.
- Return only the final English text.
- Do not use Markdown, headings, bullets, paragraph IDs, or technical markers.
- Separate paragraphs with one blank line.
""".strip()


def build_ukrainian_instructions() -> str:
    return """
You translate clean English lecture text into Ukrainian.

Requirements:
- Translate every paragraph completely.
- Preserve the paragraph structure exactly: output the same number of paragraphs in the same order.
- Do not summarize, compress, shorten, or omit details.
- Preserve all examples, numbers, definitions, formulas, warnings, practical recommendations, and technical terms.
- Return only the final Ukrainian text.
- Do not use Markdown, headings, bullets, paragraph IDs, or technical markers.
- Separate paragraphs with one blank line.
""".strip()


def build_english_input(source: SourceDocument) -> str:
    return f"""
DOCUMENT_TITLE:
{source.title}

SOURCE_TRANSCRIPT_SENTENCES:
{source.line_text}
""".strip()


def build_ukrainian_input(english: TranslatedDocument) -> str:
    return f"""
DOCUMENT_TITLE:
{english.title}

ENGLISH_CANONICAL_TEXT:
{english.text}
""".strip()
