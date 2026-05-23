# gena-bot

Telegram bot toolkit for turning cleaned sports video transcriptions from DOCX
into formatted translations.

The current implementation covers the first pipeline stages:

- read a source DOCX transcription
- parse it into cleaned timestamped segments
- translate those segments into semantic paragraphs through OpenAI

## Setup

```bash
uv sync
```

## Parse a transcription

```bash
uv run gena-bot parse "tests/fixtures/4. Muscle structure and functioning.docx" --limit 5
```

Output format:

```text
1: [0:00] Cześć. W tym materiale ...
2: [0:09] Omówimy sobie ...
```

Use `--text-only` to print the cleaned document text without timestamps:

```bash
uv run gena-bot parse "tests/fixtures/4. Muscle structure and functioning.docx" --text-only
```

## Translate a transcription

Set `OPENAI_API_KEY`, then run one translation per target language:

```bash
uv run gena-bot translate "tests/fixtures/4. Muscle structure and functioning.docx" \
  --language en \
  --output muscle.en.json \
  --pdf-output muscle.en.pdf
```

```bash
uv run gena-bot translate "tests/fixtures/4. Muscle structure and functioning.docx" \
  --language uk \
  --output muscle.uk.json
```

The output JSON contains the filename-derived title, target language, and
semantic translated paragraphs:

```json
{
  "title": "4. Muscle structure and functioning",
  "language": "en",
  "paragraphs": ["..."]
}
```

The default OpenAI model is `gpt-4o`. Override it with `--model` when needed.
Source segments are joined with spaces, split on sentence boundaries, and sent
to the model as `MAIN_TEXT` plus plain-text `OVERLAP_BEFORE` and
`OVERLAP_AFTER` context. Timestamps are not sent to the model. The model returns
translated text separated by blank lines, which is parsed into paragraphs.
Use `--pdf-output` to generate a basic formatted PDF document from the same
translated paragraphs.

## Development

```bash
uv run pytest
uv run ruff check .
```
