from pathlib import Path
import html
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle,
    HRFlowable, KeepTogether,
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "FRONTEND_REPORT.md"
OUTPUT = ROOT / "output" / "pdf" / "CPLANT_Viva_Guide.pdf"

pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", r"C:\Windows\Fonts\ariali.ttf"))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic", boldItalic="Arial-Bold")

GREEN = colors.HexColor("#315B3B")
DARK = colors.HexColor("#203028")
MUTED = colors.HexColor("#5F6C63")
PALE = colors.HexColor("#F2F6EF")
LINE = colors.HexColor("#D7E0D6")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="BodyC", parent=styles["BodyText"], fontName="Arial", fontSize=9.2, leading=13.3, textColor=DARK, spaceAfter=6, allowWidows=0, allowOrphans=0))
styles.add(ParagraphStyle(name="TitleC", fontName="Arial-Bold", fontSize=26, leading=31, textColor=GREEN, alignment=TA_CENTER, spaceAfter=12))
styles.add(ParagraphStyle(name="SubtitleC", fontName="Arial", fontSize=12, leading=17, textColor=MUTED, alignment=TA_CENTER, spaceAfter=10))
styles.add(ParagraphStyle(name="H1C", fontName="Arial-Bold", fontSize=17, leading=21, textColor=GREEN, spaceBefore=14, spaceAfter=7, keepWithNext=True))
styles.add(ParagraphStyle(name="H2C", fontName="Arial-Bold", fontSize=12.5, leading=16, textColor=DARK, spaceBefore=10, spaceAfter=5, keepWithNext=True))
styles.add(ParagraphStyle(name="H3C", fontName="Arial-Bold", fontSize=10.5, leading=14, textColor=GREEN, spaceBefore=8, spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle(name="SmallC", fontName="Arial", fontSize=8, leading=10.5, textColor=MUTED, spaceAfter=4))
styles.add(ParagraphStyle(name="QuoteC", fontName="Arial-Italic", fontSize=9.3, leading=14, textColor=DARK, leftIndent=12, rightIndent=10, borderColor=GREEN, borderWidth=2, borderPadding=7, backColor=PALE, spaceBefore=4, spaceAfter=9))
styles.add(ParagraphStyle(name="CellC", fontName="Arial", fontSize=7.8, leading=10.5, textColor=DARK, spaceAfter=0))
styles.add(ParagraphStyle(name="CellHeadC", fontName="Arial-Bold", fontSize=8, leading=10.5, textColor=colors.white, spaceAfter=0))

def inline(text):
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<link href="\2" color="#315B3B"><u>\1</u></link>', text)
    text = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    return text

def is_table_line(line):
    return line.strip().startswith("|") and line.strip().endswith("|")

def table_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]

def footer(canvas, doc):
    canvas.saveState()
    w, h = letter
    if doc.page > 1:
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(doc.leftMargin, h - 0.48 * inch, w - doc.rightMargin, h - 0.48 * inch)
        canvas.setFont("Arial", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(doc.leftMargin, h - 0.38 * inch, "CO-PLANT | VIVA PROJECT GUIDE")
        canvas.line(doc.leftMargin, 0.48 * inch, w - doc.rightMargin, 0.48 * inch)
        canvas.drawString(doc.leftMargin, 0.31 * inch, "Project walkthrough and frontend report")
        canvas.drawRightString(w - doc.rightMargin, 0.31 * inch, f"Page {doc.page}")
    canvas.restoreState()

def build():
    text = SOURCE.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    title = "CO-PLANT Frontend Guide"
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        lines = lines[1:]

    doc = SimpleDocTemplate(
        str(OUTPUT), pagesize=letter,
        rightMargin=0.66 * inch, leftMargin=0.66 * inch,
        topMargin=0.72 * inch, bottomMargin=0.67 * inch,
        title="CO-PLANT Viva and Frontend Guide",
        author="CO-PLANT Project Team",
        subject="Project architecture, features, implementation, and viva walkthrough",
    )
    story = [Spacer(1, 1.1 * inch), Paragraph(html.escape(title), styles["TitleC"]),
             Paragraph("Project overview, implementation guide, and viva walkthrough", styles["SubtitleC"]),
             Spacer(1, 0.2 * inch), HRFlowable(width="45%", thickness=2, color=GREEN, hAlign="CENTER"),
             Spacer(1, 0.28 * inch),
             Paragraph("A plain-language guide to how CO-PLANT is built and how its main features work, followed by a step-by-step explanation you can use in a viva.", styles["SubtitleC"]),
             Spacer(1, 0.2 * inch),
             Paragraph("Includes the frontend, backend, database, map, authentication, model services, healthcards, setup sequence, and short viva answers.", styles["SmallC"]),
             PageBreak()]

    i = 0
    paragraph_lines = []
    list_kind = None
    list_items = []

    def flush_paragraph():
        nonlocal paragraph_lines
        if paragraph_lines:
            story.append(Paragraph(inline(" ".join(paragraph_lines)), styles["BodyC"]))
            paragraph_lines = []

    def flush_list():
        nonlocal list_items, list_kind
        if list_items:
            for item in list_items:
                story.append(Paragraph(("&#8226; " if list_kind == "bullet" else "") + inline(item), styles["BodyC"] if list_kind == "bullet" else styles["BodyC"]))
            list_items = []
        list_kind = None

    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            flush_paragraph(); flush_list(); i += 1; continue
        if line == "---":
            flush_paragraph(); flush_list(); story.append(Spacer(1, 4)); story.append(HRFlowable(width="100%", thickness=0.6, color=LINE, spaceAfter=7)); i += 1; continue
        if is_table_line(raw):
            flush_paragraph(); flush_list()
            table_lines = []
            while i < len(lines) and is_table_line(lines[i]):
                table_lines.append(table_cells(lines[i])); i += 1
            table_lines = [row for row in table_lines if not all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in row)]
            if table_lines:
                ncols = max(map(len, table_lines))
                table_lines = [row + [""] * (ncols - len(row)) for row in table_lines]
                data = []
                for ridx, row in enumerate(table_lines):
                    style = styles["CellHeadC"] if ridx == 0 else styles["CellC"]
                    data.append([Paragraph(inline(c), style) for c in row])
                avail = letter[0] - doc.leftMargin - doc.rightMargin
                widths = [avail / ncols] * ncols
                if ncols == 2:
                    widths = [avail * 0.32, avail * 0.68]
                elif ncols >= 3:
                    widths = [avail / ncols] * ncols
                t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), GREEN),
                    ("GRID", (0, 0), (-1, -1), 0.35, LINE),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]))
                story += [t, Spacer(1, 8)]
            continue
        if line.startswith("#"):
            flush_paragraph(); flush_list()
            level = min(len(line) - len(line.lstrip("#")), 4)
            heading = line[level:].strip()
            if level == 1:
                story.append(Paragraph(inline(heading), styles["H1C"]))
            elif level == 2:
                story.append(Paragraph(inline(heading), styles["H1C"]))
            elif level == 3:
                story.append(Paragraph(inline(heading), styles["H2C"]))
            else:
                story.append(Paragraph(inline(heading), styles["H3C"]))
            i += 1; continue
        if line.startswith("> "):
            flush_paragraph(); flush_list()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip()); i += 1
            story.append(Paragraph(inline(" ".join(quote)), styles["QuoteC"]))
            continue
        if line.startswith("- "):
            flush_paragraph()
            if list_kind not in (None, "bullet"):
                flush_list()
            list_kind = "bullet"
            list_items.append(line[2:])
            i += 1; continue
        num = re.match(r"^(\d+)\.\s+(.*)$", line)
        if num:
            flush_paragraph()
            if list_kind not in (None, "number"):
                flush_list()
            list_kind = "number"
            list_items.append(f'{num.group(1)}. {num.group(2)}')
            i += 1; continue
        flush_list()
        paragraph_lines.append(line)
        i += 1
    flush_paragraph(); flush_list()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)

if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    build()
    print(OUTPUT)
