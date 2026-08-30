#!/usr/bin/env python3
"""Render the two Chinese DOCX deliverables to searchable PDFs with a CID CJK font.

This fallback is intentionally independent of locally installed desktop fonts.
It preserves paragraphs and tables in document order and is used by the package
builder so Chinese glyphs remain visible in minimal Linux environments.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.table import Table as DocxTable
from docx.text.paragraph import Paragraph as DocxParagraph
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = ROOT / "01_raw_data/software_sources/fonts/SimHei.ttf"
FONT_NAME = "CJKPortable"


def iter_blocks(parent):
    if isinstance(parent, DocxDocument):
        body = parent.element.body
    else:
        raise TypeError(type(parent))
    for child in body.iterchildren():
        if child.tag.endswith("}p"):
            yield DocxParagraph(child, parent)
        elif child.tag.endswith("}tbl"):
            yield DocxTable(child, parent)


def clean(text: str) -> str:
    return " ".join(text.replace("☐", "□").replace("\u2011", "-").split())


def make_styles():
    if FONT_NAME not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT_NAME, str(FONT_PATH)))
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("CJKTitle", parent=base["Title"], fontName=FONT_NAME, fontSize=18, leading=24, textColor=colors.HexColor("#173B52"), alignment=TA_CENTER, spaceAfter=12),
        "h1": ParagraphStyle("CJKH1", parent=base["Heading1"], fontName=FONT_NAME, fontSize=13, leading=18, textColor=colors.HexColor("#173B52"), spaceBefore=8, spaceAfter=5),
        "h2": ParagraphStyle("CJKH2", parent=base["Heading2"], fontName=FONT_NAME, fontSize=11, leading=15, textColor=colors.HexColor("#315A74"), spaceBefore=6, spaceAfter=4),
        "body": ParagraphStyle("CJKBody", parent=base["BodyText"], fontName=FONT_NAME, fontSize=8.3, leading=12.2, textColor=colors.HexColor("#111111"), alignment=TA_LEFT, spaceAfter=3),
        "small": ParagraphStyle("CJKSmall", parent=base["BodyText"], fontName=FONT_NAME, fontSize=6.8, leading=9.2, textColor=colors.HexColor("#111111"), alignment=TA_LEFT),
        "table_head": ParagraphStyle("CJKTableHead", parent=base["BodyText"], fontName=FONT_NAME, fontSize=6.8, leading=8.8, textColor=colors.white),
    }


def page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont(FONT_NAME, 8)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawCentredString(letter[0] / 2, 10 * mm, str(doc.page))
    canvas.restoreState()


def render_docx(source: Path, target: Path):
    styles = make_styles()
    docx = Document(source)
    pdf = SimpleDocTemplate(
        str(target), pagesize=letter,
        leftMargin=16 * mm, rightMargin=16 * mm,
        topMargin=15 * mm, bottomMargin=16 * mm,
        title=source.stem,
    )
    usable = letter[0] - 32 * mm
    story = []
    first = True
    for block in iter_blocks(docx):
        if isinstance(block, DocxParagraph):
            text = clean(block.text)
            if not text:
                continue
            style_name = (block.style.name or "").lower()
            if first or "title" in style_name:
                style = styles["title"]
                first = False
            elif "heading 1" in style_name or "标题 1" in style_name:
                style = styles["h1"]
            elif "heading 2" in style_name or "标题 2" in style_name:
                style = styles["h2"]
            else:
                style = styles["body"]
            story.append(Paragraph(escape(text), style))
        else:
            rows = []
            max_cols = max((len(row.cells) for row in block.rows), default=1)
            for ridx, row in enumerate(block.rows):
                cells = []
                for cell in row.cells:
                    txt = clean(cell.text)
                    sty = styles["table_head"] if ridx == 0 else styles["small"]
                    cells.append(Paragraph(escape(txt), sty))
                while len(cells) < max_cols:
                    cells.append(Paragraph("", styles["small"]))
                rows.append(cells)
            if not rows:
                continue
            col_widths = [usable / max_cols] * max_cols
            tab = Table(rows, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
            tab.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315A74")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#66717A")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6F8")]),
            ]))
            story.extend([Spacer(1, 2 * mm), tab, Spacer(1, 2 * mm)])
    pdf.build(story, onFirstPage=page_number, onLaterPages=page_number)


def main():
    jobs = [
        (ROOT / "14_submission_package/PLOS_CompBio_Submission_Checklist_CN.docx", ROOT / "14_submission_package/PLOS_CompBio_Submission_Checklist_CN.pdf"),
        (ROOT / "16_reproducibility_guides/新增外部验证说明_CN.docx", ROOT / "16_reproducibility_guides/新增外部验证说明_CN.pdf"),
    ]
    for source, target in jobs:
        render_docx(source, target)
        print(target)


if __name__ == "__main__":
    main()
