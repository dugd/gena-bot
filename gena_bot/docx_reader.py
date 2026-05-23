from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


WORD_NAMESPACE = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
DOCUMENT_XML = "word/document.xml"


class DocxReadError(Exception):
    """Raised when a DOCX file cannot be read as a Word document."""


@dataclass(frozen=True)
class DocxParagraph:
    index: int
    text: str


def read_docx_paragraphs(path: str | Path, *, include_empty: bool = False) -> list[DocxParagraph]:
    """Read paragraphs from a .docx file preserving their document order."""
    document_path = Path(path)
    document_xml = _read_document_xml(document_path)

    try:
        root = ElementTree.fromstring(document_xml)
    except ElementTree.ParseError as exc:
        raise DocxReadError(f"Invalid Word XML in {document_path}") from exc

    paragraphs: list[DocxParagraph] = []
    for paragraph in root.findall(".//w:body/w:p", WORD_NAMESPACE):
        text = _paragraph_text(paragraph)
        if text or include_empty:
            paragraphs.append(DocxParagraph(index=len(paragraphs) + 1, text=text))

    return paragraphs


def read_docx_text(path: str | Path, *, include_empty: bool = False) -> str:
    """Read a .docx file as newline-separated paragraph text."""
    return "\n".join(
        paragraph.text
        for paragraph in read_docx_paragraphs(path, include_empty=include_empty)
    )


def _read_document_xml(path: Path) -> bytes:
    try:
        with ZipFile(path) as docx:
            try:
                return docx.read(DOCUMENT_XML)
            except KeyError as exc:
                raise DocxReadError(f"{path} is not a valid Word .docx file") from exc
    except FileNotFoundError:
        raise
    except BadZipFile as exc:
        raise DocxReadError(f"{path} is not a valid .docx archive") from exc


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag == _word_tag("t") and node.text:
            parts.append(node.text)
        elif node.tag == _word_tag("tab"):
            parts.append("\t")
        elif node.tag == _word_tag("br"):
            parts.append("\n")
    return "".join(parts).strip()


def _word_tag(name: str) -> str:
    return f"{{{WORD_NAMESPACE['w']}}}{name}"
