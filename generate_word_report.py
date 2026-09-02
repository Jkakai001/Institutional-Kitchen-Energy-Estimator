"""Generate the institutional kitchen report as a formatted Word document.

The HTML file remains the editable report source. This converter intentionally
creates native Word tables instead of relying on macOS HTML conversion, which
flattens table cells into ordinary paragraphs.
"""

from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


SOURCE = Path("Institutional_Kitchen_Energy_Report.html")
OUTPUT = Path("Institutional_Kitchen_Energy_Report.docx")
NAVY = "243B6B"
BLUE = "2D4578"
PALE_BLUE = "F4F7FB"
LIGHT_BORDER = "CDD5E2"


def set_cell_shading(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = tc_pr.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        tc_pr.append(shading)
    shading.set(qn("w:fill"), color)


def set_cell_margins(cell, top=90, start=90, bottom=90, end=90):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def prevent_row_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, end))


def add_inline(paragraph, node, bold=False, italic=False):
    if isinstance(node, NavigableString):
        text = str(node)
        if text:
            run = paragraph.add_run(text)
            run.bold = bold
            run.italic = italic
        return
    if not isinstance(node, Tag):
        return
    if node.name == "br":
        paragraph.add_run().add_break()
        return
    next_bold = bold or node.name in {"strong", "b"}
    next_italic = italic or node.name in {"em", "i"}
    for child in node.children:
        add_inline(paragraph, child, next_bold, next_italic)


def fill_paragraph(paragraph, tag):
    for child in tag.children:
        add_inline(paragraph, child)
    return paragraph


def add_table(document, tag):
    html_rows = tag.find_all("tr", recursive=True)
    if not html_rows:
        return
    column_count = max(len(row.find_all(["th", "td"], recursive=False)) for row in html_rows)
    table = document.add_table(rows=len(html_rows), cols=column_count)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    for row_index, html_row in enumerate(html_rows):
        word_row = table.rows[row_index]
        prevent_row_split(word_row)
        html_cells = html_row.find_all(["th", "td"], recursive=False)
        is_header = any(cell.name == "th" for cell in html_cells)
        if is_header:
            repeat_table_header(word_row)
        for column_index, html_cell in enumerate(html_cells):
            cell = word_row.cells[column_index]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            if "number" in (html_cell.get("class") or []):
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            fill_paragraph(paragraph, html_cell)
            for run in paragraph.runs:
                run.font.name = "Arial"
                run.font.size = Pt(8.5)
                if is_header:
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
            if is_header:
                set_cell_shading(cell, NAVY)
            elif row_index % 2 == 0:
                set_cell_shading(cell, PALE_BLUE)

    document.add_paragraph().paragraph_format.space_after = Pt(0)


def add_callout(document, tag):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.3)
    paragraph.paragraph_format.right_indent = Cm(0.3)
    paragraph.paragraph_format.space_before = Pt(5)
    paragraph.paragraph_format.space_after = Pt(9)
    fill_paragraph(paragraph, tag)
    p_pr = paragraph._p.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), "FFF6DF" if "warning" in (tag.get("class") or []) else "EEF4FF")
    p_pr.append(shading)


def configure_document(document):
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.1)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.0)
    add_page_number(section.footer.paragraphs[0])

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.15

    for style_name, size, color in (
        ("Title", 26, NAVY),
        ("Heading 1", 16, NAVY),
        ("Heading 2", 12.5, BLUE),
        ("Heading 3", 11.5, BLUE),
    ):
        style = styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(5)


def add_cover(document, section):
    document.add_paragraph().paragraph_format.space_after = Pt(85)
    heading = document.add_paragraph(style="Title")
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title = section.find("h1")
    if title:
        fill_paragraph(heading, title)
    for paragraph_tag in section.find_all("p", recursive=False):
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fill_paragraph(paragraph, paragraph_tag)
        if "subtitle" in (paragraph_tag.get("class") or []):
            for run in paragraph.runs:
                run.font.size = Pt(14)
                run.font.color.rgb = RGBColor.from_string("536079")
    document.add_page_break()


def build_document():
    soup = BeautifulSoup(SOURCE.read_text(encoding="utf-8"), "html.parser")
    document = Document()
    configure_document(document)

    for node in soup.body.children:
        if isinstance(node, NavigableString) or not isinstance(node, Tag):
            continue
        classes = node.get("class") or []
        if node.name == "section" and "cover" in classes:
            add_cover(document, node)
        elif node.name in {"h1", "h2", "h3"}:
            if "page-break" in classes:
                document.add_page_break()
            level = {"h1": 0, "h2": 1, "h3": 2}[node.name]
            heading = document.add_heading(level=level)
            fill_paragraph(heading, node)
        elif node.name == "p":
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            fill_paragraph(paragraph, node)
            if "small" in classes:
                for run in paragraph.runs:
                    run.font.size = Pt(8.5)
                    run.font.color.rgb = RGBColor.from_string("626D82")
        elif node.name in {"ul", "ol"}:
            style = "List Bullet" if node.name == "ul" else "List Number"
            for item in node.find_all("li", recursive=False):
                paragraph = document.add_paragraph(style=style)
                fill_paragraph(paragraph, item)
        elif node.name == "table":
            add_table(document, node)
        elif node.name == "div" and any(name in classes for name in ("callout", "warning", "finding")):
            add_callout(document, node)
        elif node.name == "div" and "toc" in classes:
            for item in node.find_all("p", recursive=False):
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.left_indent = Cm(0.5)
                fill_paragraph(paragraph, item)

    document.save(OUTPUT)


if __name__ == "__main__":
    build_document()
