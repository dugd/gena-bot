from pathlib import Path

import pytest

from gena_bot.docx_reader import DocxReadError, read_docx_paragraphs, read_docx_text


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SOURCE_DOCX = FIXTURES_DIR / "4. Muscle structure and functioning.docx"


def test_reads_source_docx_paragraphs_in_order() -> None:
    paragraphs = read_docx_paragraphs(SOURCE_DOCX)

    assert len(paragraphs) == 656
    assert paragraphs[0].index == 1
    assert paragraphs[0].text == "0:00"
    assert paragraphs[1].text.startswith("Cześć. W tym materiale")
    assert paragraphs[2].text == "0:09"


def test_reads_source_docx_as_paragraph_text() -> None:
    text = read_docx_text(SOURCE_DOCX)

    assert text.startswith("0:00\nCześć. W tym materiale")
    assert "1 минута 3 секунды" in text


def test_rejects_non_docx_file(tmp_path: Path) -> None:
    invalid_file = tmp_path / "input.docx"
    invalid_file.write_text("not a docx archive")

    with pytest.raises(DocxReadError):
        read_docx_paragraphs(invalid_file)
