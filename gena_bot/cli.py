from __future__ import annotations

import argparse
from pathlib import Path

from gena_bot.transcript import parse_transcript_docx


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Parse cleaned transcript segments from a DOCX transcription file.",
    )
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
    args = parser.parse_args()

    document = parse_transcript_docx(args.docx_path)
    selected_segments = document.segments[: args.limit] if args.limit else document.segments

    if args.text_only:
        print("\n".join(segment.text for segment in selected_segments))
    else:
        for index, segment in enumerate(selected_segments, start=1):
            timestamp = segment.timestamp.normalized if segment.timestamp else "no timestamp"
            print(f"{index}: [{timestamp}] {segment.text}")

    print(f"\nParsed {len(document.segments)} transcript segments from {args.docx_path}")
