from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from gena_bot.openai_provider import OpenAITranscriptTranslator
from gena_bot.pdf_writer import write_translated_pdf
from gena_bot.transcript import parse_transcript_docx
from gena_bot.translation import (
    DEFAULT_ENGLISH_MODEL,
    DEFAULT_UKRAINIAN_MODEL,
    load_source_document,
    output_pdf_path,
    translate_transcript,
)


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Parse and translate DOCX transcription files.",
    )
    subparsers = parser.add_subparsers(dest="command")
    _add_parse_command(subparsers)
    _add_translate_command(subparsers)
    _add_telegram_command(subparsers)

    if _looks_like_legacy_parse_command():
        args = _parse_legacy_args(parser)
    else:
        args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return

    if args.command == "translate":
        _run_translate(args)
    elif args.command == "telegram":
        _run_telegram()
    else:
        _run_parse(args)


def _add_parse_command(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    parser = subparsers.add_parser(
        "parse",
        help="Parse cleaned transcript segments from a DOCX file.",
    )
    _add_parse_arguments(parser)


def _add_parse_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("docx_path", type=Path, help="Path to the source .docx file")
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Print only the first N segments. Prints all segments by default.",
    )
    parser.add_argument(
        "--text-only",
        action="store_true",
        help="Print only cleaned transcript text without timestamps.",
    )


def _add_translate_command(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    parser = subparsers.add_parser(
        "translate",
        help="Translate a DOCX transcript into English and optional Ukrainian PDFs.",
    )
    parser.add_argument("docx_path", type=Path, help="Path to the source .docx file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Directory for generated PDFs. Defaults to the source file directory.",
    )
    parser.add_argument(
        "--english-model",
        default=DEFAULT_ENGLISH_MODEL,
        help="OpenAI model for the English canonical translation.",
    )
    parser.add_argument(
        "--ukrainian-model",
        default=DEFAULT_UKRAINIAN_MODEL,
        help="OpenAI model for the Ukrainian translation.",
    )
    parser.add_argument(
        "--ukrainian",
        dest="include_ukrainian",
        action="store_true",
        default=True,
        help="Generate the Ukrainian PDF. Enabled by default.",
    )
    parser.add_argument(
        "--no-ukrainian",
        dest="include_ukrainian",
        action="store_false",
        help="Generate only the English PDF.",
    )


def _add_telegram_command(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    subparsers.add_parser(
        "telegram",
        help="Run the private Telegram bot application.",
    )


def _looks_like_legacy_parse_command() -> bool:
    return len(sys.argv) > 1 and sys.argv[1] not in {
        "parse",
        "translate",
        "telegram",
        "-h",
        "--help",
    }


def _parse_legacy_args(root_parser: argparse.ArgumentParser) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=f"{root_parser.prog} parse",
        description="Parse cleaned transcript segments from a DOCX transcription file.",
    )
    _add_parse_arguments(parser)
    args = parser.parse_args()
    args.command = "parse"
    return args


def _run_parse(args: argparse.Namespace) -> None:
    document = parse_transcript_docx(args.docx_path)
    selected_segments = (
        document.segments[: args.limit] if args.limit else document.segments
    )

    if args.text_only:
        print("\n".join(segment.text for segment in selected_segments))
    else:
        for index, segment in enumerate(selected_segments, start=1):
            timestamp = (
                segment.timestamp.normalized if segment.timestamp else "no timestamp"
            )
            print(f"{index}: [{timestamp}] {segment.text}")

    print(
        f"\nParsed {len(document.segments)} transcript segments from {args.docx_path}"
    )


def _run_translate(args: argparse.Namespace) -> None:
    source = load_source_document(args.docx_path)
    translator = OpenAITranscriptTranslator(
        english_model=args.english_model,
        ukrainian_model=args.ukrainian_model,
    )
    result = translate_transcript(
        source,
        translator=translator,
        include_ukrainian=args.include_ukrainian,
    )

    english_path = output_pdf_path(
        args.docx_path,
        language_suffix="EN",
        output_dir=args.output_dir,
    )
    write_translated_pdf(result.english, english_path)
    print(f"English PDF: {english_path}")

    if result.ukrainian:
        ukrainian_path = output_pdf_path(
            args.docx_path,
            language_suffix="UK",
            output_dir=args.output_dir,
        )
        write_translated_pdf(result.ukrainian, ukrainian_path)
        print(f"Ukrainian PDF: {ukrainian_path}")

    if result.warnings:
        print("\nWarnings:", file=sys.stderr)
        for warning in result.warnings:
            print(f"- [{warning.language}] {warning.message}", file=sys.stderr)


def _run_telegram() -> None:
    from gena_bot.bot.app import main as run_telegram_bot

    run_telegram_bot()
