# gena-bot

Telegram bot toolkit for turning cleaned sports video transcriptions from DOCX
into formatted translations.

The current implementation covers the main local pipeline stages:

- read a source DOCX transcription
- parse it into cleaned timestamped segments
- generate a canonical English translation through OpenAI
- optionally translate the English canonical version into Ukrainian
- export generated documents as PDF files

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

Set `OPENAI_API_KEY`, then run:

```bash
uv run gena-bot translate "tests/fixtures/4. Muscle structure and functioning.docx" \
  --output-dir results
```

The command always generates an English PDF and generates a Ukrainian PDF by
default:

- `results/4. Muscle structure and functioning_EN.pdf`
- `results/4. Muscle structure and functioning_UK.pdf`

Use `--no-ukrainian` to generate only the English PDF.

The English translation uses `gpt-5.5` by default and is treated as the
canonical source for the Ukrainian translation. The Ukrainian translation uses
`gpt-5.4-mini` by default. Override them with `--english-model` and
`--ukrainian-model` when needed.

Generated PDFs are saved even when non-fatal validation warnings are detected,
such as possible missing numbers or paragraph-count drift. Empty model output
still fails because there is no usable document to export.

## Run the Telegram bot

Set `OPENAI_API_KEY`, `BOT_API_TOKEN`, and the single allowed `CHAT_ID`, then run:

```bash
uv run gena-bot telegram
```

or:

```bash
uv run gena-bot-telegram
```

The Telegram UI is Ukrainian. The bot accepts one `.docx` document from the
allowed chat, generates an English PDF by default, and then shows a button for
generating the Ukrainian PDF from the saved English translation. The bot keeps
only one active translation job at a time; if another file arrives during
processing, it asks the client to wait.

Optional environment variables:

- `BOT_WORK_DIR` - directory for downloaded DOCX files and generated PDFs
  (`.gena-bot-work` by default)
- `BOT_LOG_LEVEL` - logging level (`INFO` by default)

## Development

```bash
uv run pytest
uv run ruff check .
```
