from pathlib import Path

from gena_bot.pdf_writer import write_translated_pdf
from gena_bot.translation import TranslatedDocument


def test_write_translated_pdf_creates_pdf_file(tmp_path: Path) -> None:
    document = TranslatedDocument(
        title="Example lecture",
        language="uk",
        paragraphs=[
            "Перший абзац перекладу.",
            "Second translated paragraph.",
        ],
    )
    output_path = tmp_path / "translation.pdf"

    write_translated_pdf(document, output_path)

    assert output_path.read_bytes().startswith(b"%PDF")
    assert output_path.stat().st_size > 1_000
