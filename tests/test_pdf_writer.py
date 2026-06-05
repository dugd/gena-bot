from pathlib import Path

from gena_bot.pdf_writer import _build_styles, write_translated_pdf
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


def test_body_style_avoids_widows_and_orphans() -> None:
    styles = _build_styles("Helvetica", "Helvetica-Bold")

    assert styles["Body"].allowWidows == 0
    assert styles["Body"].allowOrphans == 0
    assert styles["Body"].spaceAfter > 0
