from pathlib import Path

import pytest

from gena_bot.docx_reader import DocxReadError, read_docx_paragraphs, read_docx_text

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SOURCE_DOCX_MULTILINE = FIXTURES_DIR / "4. Muscle structure and functioning.docx"
SOURCE_DOCX_ONELINE = (
    FIXTURES_DIR / "2_8. Anatomy of the lower limb - hip and thigh.docx"
)


def test_reads_source_docx_paragraphs_in_order_multiline() -> None:
    paragraphs = read_docx_paragraphs(SOURCE_DOCX_MULTILINE)

    assert len(paragraphs) == 656
    assert paragraphs[0].index == 1
    assert paragraphs[0].text == "0:00"
    assert paragraphs[1].text.startswith("Cześć. W tym materiale")
    assert paragraphs[2].text == "0:09"


def test_reads_source_docx_as_paragraph_text_multiline() -> None:
    text = read_docx_text(SOURCE_DOCX_MULTILINE)

    assert text.startswith("0:00\nCześć. W tym materiale")
    assert "1 минута 3 секунды" in text


def test_reads_source_docx_paragraphs_in_order_oneline() -> None:
    paragraphs = read_docx_paragraphs(SOURCE_DOCX_ONELINE)

    assert len(paragraphs) == 580
    assert paragraphs[0].index == 1
    assert paragraphs[0].text.startswith("(00:00)Cześć, w tej prezentacji zajmiemy")
    assert "Podudzie będzie poruszone" in paragraphs[1].text


def test_reads_source_docx_as_paragraph_text_oneline() -> None:
    text = read_docx_text(SOURCE_DOCX_ONELINE)

    assert text.startswith("(00:00)Cześć, w tej prezentacji zajmiemy")
    assert "no to byłoby tutaj bardzo" in text


def test_rejects_non_docx_file(tmp_path: Path) -> None:
    invalid_file = tmp_path / "input.docx"
    invalid_file.write_text("not a docx archive")

    with pytest.raises(DocxReadError):
        read_docx_paragraphs(invalid_file)
