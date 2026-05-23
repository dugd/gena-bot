# gena-bot

Telegram bot toolkit for turning cleaned sports video transcriptions from DOCX
into formatted translations.

The current implementation covers the first pipeline stage: reading a source
DOCX transcription and parsing it into cleaned timestamped segments.

## Setup

```bash
uv sync
```

## Parse a transcription

```bash
uv run gena-bot "tests/fixtures/4. Muscle structure and functioning.docx" --limit 5
```

Output format:

```text
1: [0:00] Cześć. W tym materiale ...
2: [0:09] Omówimy sobie ...
```

Use `--text-only` to print the cleaned document text without timestamps:

```bash
uv run gena-bot "tests/fixtures/4. Muscle structure and functioning.docx" --text-only
```

## Development

```bash
uv run pytest
uv run ruff check .
```
