from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from gena_bot.openai_provider import DEFAULT_OPENAI_MODEL, OpenAITranslator
from gena_bot.pdf_writer import write_translated_pdf
from gena_bot.transcript import parse_transcript_docx
from gena_bot.translation import (
    DEFAULT_MAX_MAIN_WORDS,
    DEFAULT_OVERLAP_WORDS,
    load_source_document,
    translate_document,
)


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Parse and translate DOCX transcription files.",
    )
    subparsers = parser.add_subparsers(dest="command")
    _add_parse_command(subparsers)
    _add_translate_command(subparsers)

    if _looks_like_legacy_parse_command():
        args = _parse_legacy_args(parser)
    else:
        args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return

    if args.command == "translate":
        _run_translate(args)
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
        help="Translate a DOCX transcript into semantic paragraphs.",
    )
    parser.add_argument("docx_path", type=Path, help="Path to the source .docx file")
    parser.add_argument(
        "--language",
        choices=("en", "uk"),
        required=True,
        help="Target translation language.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_OPENAI_MODEL,
        help="OpenAI model to use.",
    )
    parser.add_argument(
        "--max-main-words",
        type=int,
        default=DEFAULT_MAX_MAIN_WORDS,
        help="Approximate maximum source words in each main chunk.",
    )
    parser.add_argument(
        "--overlap-words",
        type=int,
        default=DEFAULT_OVERLAP_WORDS,
        help="Approximate source words to include as previous/next context.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path for translated JSON output. Prints to stdout by default.",
    )
    parser.add_argument(
        "--pdf-output",
        type=Path,
        help="Optional path for translated PDF output.",
    )


def _looks_like_legacy_parse_command() -> bool:
    return len(sys.argv) > 1 and sys.argv[1] not in {
        "parse",
        "translate",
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
    translator = OpenAITranslator(model=args.model)
    document = translate_document(
        source,
        target_language=args.language,
        translator=translator,
        max_main_words=args.max_main_words,
        overlap_words=args.overlap_words,
    )
    payload = {
        "title": document.title,
        "language": document.language,
        "paragraphs": document.paragraphs,
    }
    output = json.dumps(payload, ensure_ascii=False, indent=2)

    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)

    if args.pdf_output:
        write_translated_pdf(document, args.pdf_output)
