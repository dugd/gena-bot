from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from gena_bot.translation import TranslatedDocument

FONT_PATHS = {
    "regular": (
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ),
    "bold": (
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
}
DEFAULT_FONT = "Helvetica"
DEFAULT_BOLD_FONT = "Helvetica-Bold"
UNICODE_FONT = "DejaVuSans"
UNICODE_BOLD_FONT = "DejaVuSans-Bold"


def write_translated_pdf(document: TranslatedDocument, path: str | Path) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    font_name, bold_font_name = _register_fonts()
    styles = _build_styles(font_name, bold_font_name)
    story = [
        Paragraph(_escape_text(document.title), styles["Title"]),
        Spacer(1, 5 * mm),
        Paragraph(f"Language: {_escape_text(document.language)}", styles["Meta"]),
        Spacer(1, 9 * mm),
    ]

    for paragraph in document.paragraphs:
        body = Paragraph(_escape_text(paragraph), styles["Body"])
        if _word_count(paragraph) <= 80:
            story.append(KeepTogether([body]))
        else:
            story.append(body)

    pdf = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=document.title,
        author="gena-bot",
    )
    pdf.build(story)


def _register_fonts() -> tuple[str, str]:
    regular = _first_existing(FONT_PATHS["regular"])
    bold = _first_existing(FONT_PATHS["bold"])
    if regular and bold:
        pdfmetrics.registerFont(TTFont(UNICODE_FONT, regular))
        pdfmetrics.registerFont(TTFont(UNICODE_BOLD_FONT, bold))
        return UNICODE_FONT, UNICODE_BOLD_FONT
    return DEFAULT_FONT, DEFAULT_BOLD_FONT


def _first_existing(paths: tuple[str, ...]) -> str | None:
    for path in paths:
        if Path(path).exists():
            return path
    return None


def _build_styles(font_name: str, bold_font_name: str) -> dict[str, ParagraphStyle]:
    base_styles = getSampleStyleSheet()
    return {
        "Title": ParagraphStyle(
            "TranslatedTitle",
            parent=base_styles["Title"],
            fontName=bold_font_name,
            fontSize=18,
            leading=23,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "Meta": ParagraphStyle(
            "TranslatedMeta",
            parent=base_styles["Normal"],
            fontName=font_name,
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            textColor=HexColor("#666666"),
        ),
        "Body": ParagraphStyle(
            "TranslatedBody",
            parent=base_styles["BodyText"],
            fontName=font_name,
            fontSize=11,
            leading=16,
            firstLineIndent=0,
            spaceAfter=4 * mm,
            allowWidows=0,
            allowOrphans=0,
        ),
    }


def _escape_text(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def _word_count(value: str) -> int:
    return len(value.split())
