# gena-bot

Private Telegram bot for translating DOCX lecture transcripts into clean PDF
documents.

The bot accepts a `.docx` transcript from one allowed Telegram chat, generates an
English PDF first, and lets the user generate a Ukrainian PDF from that saved
English version.

## Features

- Private single-chat Telegram access
- DOCX transcript parsing
- English PDF generation through OpenAI
- Optional Ukrainian PDF generation from the English result
- Persistent job state across bot restarts
- Duplicate-file and duplicate-button protection
- Source length and request-rate limits
- PDF export with basic widow/orphan control

## Setup

Install dependencies:

```bash
uv sync
```

Create `.env`:

```env
OPENAI_API_KEY=<openai-api-key>
BOT_API_TOKEN=<telegram-bot-token>
CHAT_ID=<allowed-telegram-chat-id>

BOT_WORK_DIR=.gena-bot-work
BOT_LOG_LEVEL=INFO
BOT_MAX_SOURCE_WORDS=20000
BOT_MIN_SECONDS_BETWEEN_JOBS=5
```

`CHAT_ID` is required. Messages from other chats are rejected.

## Run

```bash
uv run gena-bot-telegram
```

Alternative entry point:

```bash
uv run gena-bot telegram
```

## Telegram flow

1. Send a `.docx` file to the bot.
2. The bot generates and sends the English PDF.
3. Press `Згенерувати українську версію` under that result to generate the
   Ukrainian PDF.

Each button is tied to the specific uploaded document. If two documents are
uploaded, pressing the Ukrainian button under the first result still uses the
first document.

Generated files and job state are stored under `BOT_WORK_DIR`. If the bot
restarts, completed English jobs remain available for Ukrainian generation.

## Limits

Default limits:

- `BOT_MAX_SOURCE_WORDS=20000`
- `BOT_MIN_SECONDS_BETWEEN_JOBS=5`

The bot also avoids repeated OpenAI calls for the same uploaded file and for
already generated Ukrainian PDFs.

## CLI utilities

The CLI remains available for local inspection and manual runs.

Parse a DOCX transcript:

```bash
uv run gena-bot parse "path/to/transcript.docx" --text-only
```

Translate a DOCX transcript locally:

```bash
uv run gena-bot translate "path/to/transcript.docx" --output-dir results
```

Use `--no-ukrainian` to generate only the English PDF.

## Development

```bash
uv run mypy gena_bot tests
uv run pytest
uv run ruff check .
```
