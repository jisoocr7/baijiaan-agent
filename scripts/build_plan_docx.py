"""Generate a styled, publication-grade Word (.docx) from docs/百家安_复赛开发总计划书.md.

Usage:
    uv run python scripts/build_plan_docx.py
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "docs" / "百家安_复赛开发总计划书.md"
DOCX_PATH = ROOT / "docs" / "百家安_复赛开发总计划书.docx"

# Brand palette matching BaiJiaAn PPT
COLOR_PRIMARY = RGBColor(0x2F, 0x54, 0xEB)   # Tech Blue
COLOR_VIOLET = RGBColor(0x6D, 0x4A, 0xFF)    # openJiuwen Violet
COLOR_INK = RGBColor(0x1F, 0x23, 0x29)       # Primary Ink
COLOR_BODY = RGBColor(0x2E, 0x33, 0x3D)      # Body Text
COLOR_MUTED = RGBColor(0x64, 0x6A, 0x73)     # Muted Caption
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEX_PRIMARY = "2F54EB"
HEX_VIOLET = "6D4AFF"
HEX_SOFT_BG = "F5F7FB"
HEX_CALLOUT_BG = "F3F0FF"
HEX_ZEBRA = "F8FAFC"
HEX_BORDER = "DCE1EB"
HEX_H1_LINE = "D3C8FF"


def set_run_font(run, *, name: str = "Microsoft YaHei", size: float = 10.0, bold: bool = False, color: RGBColor = COLOR_BODY) -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    rfonts.set(qn("w:cs"), name)


def add_inline_formatted(paragraph, text: str, *, base_size: float = 10.0, base_color: RGBColor = COLOR_BODY, base_bold: bool = False) -> None:
    """Parse markdown **bold**, `code` (including nested `code` inside **bold**), and links cleanly into Word runs."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Normalize color emojis to crisp typographic symbols for consistent Word/WPS rendering
    for emo, sym in (("✅ ", "✓ "), ("✅", "✓ "), ("🎯 ", "★ "), ("🎯", "★ "), ("🏆 ", "★ "), ("🏆", "★ "), ("⚠️ ", "⚠ "), ("⚠️", "⚠ ")):
        text = text.replace(emo, sym)

    segments = re.split(r"<br\s*/?>", text)
    bold_re = re.compile(r"\*\*([^*]+)\*\*")
    code_re = re.compile(r"`([^`]+)`")

    def emit_with_code(chunk: str, *, is_bold: bool, color: RGBColor) -> None:
        pos = 0
        for m in code_re.finditer(chunk):
            if m.start() > pos:
                r = paragraph.add_run(chunk[pos : m.start()])
                set_run_font(r, size=base_size, bold=is_bold, color=color)
            rc = paragraph.add_run(m.group(1))
            set_run_font(
                rc,
                name="Consolas",
                size=max(base_size - 0.4, 8.4),
                bold=is_bold,
                color=COLOR_VIOLET if color != COLOR_WHITE else COLOR_WHITE,
            )
            pos = m.end()
        if pos < len(chunk):
            r = paragraph.add_run(chunk[pos:])
            set_run_font(r, size=base_size, bold=is_bold, color=color)

    for seg_idx, seg in enumerate(segments):
        if seg_idx > 0:
            paragraph.add_run().add_break()
        pos = 0
        for m in bold_re.finditer(seg):
            if m.start() > pos:
                emit_with_code(seg[pos : m.start()], is_bold=base_bold, color=base_color)
            emit_with_code(
                m.group(1),
                is_bold=True,
                color=COLOR_INK if base_color != COLOR_WHITE else COLOR_WHITE,
            )
            pos = m.end()
        if pos < len(seg):
            emit_with_code(seg[pos:], is_bold=base_bold, color=base_color)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcpr.append(shd)


def set_cell_margins(cell, top: int = 85, bottom: int = 85, left: int = 115, right: int = 115) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tcpr.append(tc_mar)


def set_table_borders(table, border_hex: str = HEX_BORDER) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f"""
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>
            <w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_PRIMARY}"/>
            <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>
            <w:left w:val="none"/>
            <w:right w:val="none"/>
            <w:insideV w:val="single" w:sz="4" w:space="0" w:color="EDF0F5"/>
        </w:tblBorders>
        """
    )
    tbl_pr.append(borders)


def prevent_row_split(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))


def repeat_header_row(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:tblHeader"))


def add_p_bottom_border(paragraph, color_hex: str = HEX_H1_LINE, sz: str = "10") -> None:
    ppr = paragraph._p.get_or_add_pPr()
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/></w:pBdr>'
    )
    ppr.append(p_bdr)


def add_callout_box(doc: Document, lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, HEX_CALLOUT_BG)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    tcpr = cell._tc.get_or_add_tcPr()
    tcpr.append(
        parse_xml(
            f"""
            <w:tcBorders {nsdecls("w")}>
                <w:left w:val="single" w:sz="24" w:space="0" w:color="{HEX_VIOLET}"/>
                <w:top w:val="none"/>
                <w:right w:val="none"/>
                <w:bottom w:val="none"/>
            </w:tcBorders>
            """
        )
    )
    prevent_row_split(tbl.rows[0])
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2 if idx < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.3
        add_inline_formatted(p, line, base_size=9.5, base_color=COLOR_INK)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_code_box(doc: Document, code_lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, HEX_SOFT_BG)
    set_cell_margins(cell, top=100, bottom=100, left=150, right=140)
    tcpr = cell._tc.get_or_add_tcPr()
    tcpr.append(
        parse_xml(
            f"""
            <w:tcBorders {nsdecls("w")}>
                <w:top w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
                <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
                <w:left w:val="single" w:sz="16" w:space="0" w:color="{HEX_PRIMARY}"/>
                <w:right w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>
            </w:tcBorders>
            """
        )
    )
    prevent_row_split(tbl.rows[0])
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.2
    for idx, line in enumerate(code_lines):
        if idx > 0:
            p.add_run().add_break()
        r = p.add_run(line)
        set_run_font(r, name="Consolas", size=8.3, color=COLOR_INK)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)


def compute_col_widths(headers: list[str], rows: list[list[str]], total_cm: float = 16.6) -> list[float]:
    n = len(headers)
    fixed: dict[int, float] = {}
    for i, h in enumerate(headers):
        h_clean = h.strip()
        if h_clean in ("序号", "分值"):
            fixed[i] = 1.35
        elif h_clean == "参考价":
            fixed[i] = 1.85
        elif h_clean == "日期":
            fixed[i] = 2.05
        elif h_clean == "阶段":
            fixed[i] = 2.0
        elif h_clean == "成员":
            fixed[i] = 2.05
        elif h_clean in ("软件 / 工具", "App 名称"):
            fixed[i] = 2.65
    rem_cm = total_cm - sum(fixed.values())
    flex_indices = [i for i in range(n) if i not in fixed]
    scores = {}
    for c in flex_indices:
        col_lens = [len(re.sub(r"\*\*|`|\[[^\]]+\]\([^)]+\)|<br\s*/?>", "", headers[c]))]
        for row in rows:
            if c < len(row):
                txt = re.sub(r"\*\*|`|\[[^\]]+\]\([^)]+\)|<br\s*/?>", "", row[c])
                col_lens.append(min(len(txt), 85))
        scores[c] = max(sum(col_lens) / max(len(col_lens), 1), 6.0)
    total_score = sum(scores.values()) or 1.0
    widths = [0.0] * n
    for i, w in fixed.items():
        widths[i] = w
    for c in flex_indices:
        widths[c] = max(1.8, round(rem_cm * scores[c] / total_score, 2))
    # Normalize flex widths to exact total_cm
    flex_sum = sum(widths[c] for c in flex_indices)
    if flex_indices and flex_sum > 0:
        scale = rem_cm / flex_sum
        for c in flex_indices:
            widths[c] = round(widths[c] * scale, 2)
    return widths


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl)
    col_widths = compute_col_widths(headers, rows)
    center_cols = {i for i, h in enumerate(headers) if h.strip() in ("序号", "分值", "参考价")}

    # Header row
    hdr_row = tbl.rows[0]
    repeat_header_row(hdr_row)
    prevent_row_split(hdr_row)
    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        cell.width = Cm(col_widths[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_PRIMARY)
        pad_x = 55 if c_idx in center_cols else 95
        set_cell_margins(cell, top=90, bottom=90, left=pad_x, right=pad_x)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.2
        p.paragraph_format.keep_with_next = True
        if c_idx in center_cols:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline_formatted(p, h_text.strip(), base_size=9.1, base_color=COLOR_WHITE, base_bold=True)

    # Body rows
    for r_idx, row_vals in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        prevent_row_split(row)
        bg = HEX_ZEBRA if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(len(headers)):
            cell = row.cells[c_idx]
            cell.width = Cm(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_shading(cell, bg)
            pad_x = 55 if c_idx in center_cols else 95
            set_cell_margins(cell, top=62, bottom=62, left=pad_x, right=pad_x)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.22
            if c_idx in center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            val = row_vals[c_idx].strip() if c_idx < len(row_vals) else ""
            add_inline_formatted(p, val, base_size=8.8, base_color=COLOR_BODY)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)


def add_page_number_field(run_container_p) -> None:
    r1 = run_container_p.add_run("第 ")
    set_run_font(r1, size=8.5, color=COLOR_MUTED)
    for fld_name, sep_text in (("PAGE", " / "), ("NUMPAGES", " 页")):
        fld_begin = OxmlElement("w:fldChar")
        fld_begin.set(qn("w:fldCharType"), "begin")
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = f" {fld_name} "
        fld_sep = OxmlElement("w:fldChar")
        fld_sep.set(qn("w:fldCharType"), "separate")
        fld_end = OxmlElement("w:fldChar")
        fld_end.set(qn("w:fldCharType"), "end")
        r_fld = run_container_p.add_run()
        set_run_font(r_fld, size=8.5, color=COLOR_MUTED)
        r_fld._r.append(fld_begin)
        r_fld._r.append(instr)
        r_fld._r.append(fld_sep)
        r_fld._r.append(fld_end)
        r_sep = run_container_p.add_run(sep_text)
        set_run_font(r_sep, size=8.5, color=COLOR_MUTED)


def add_cover_header(doc: Document) -> None:
    # Sleek top accent banner table
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    cell = banner.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, HEX_PRIMARY)
    set_cell_margins(cell, top=180, bottom=180, left=220, right=200)
    prevent_row_split(banner.rows[0])

    p_kicker = cell.paragraphs[0]
    p_kicker.paragraph_format.space_before = Pt(0)
    p_kicker.paragraph_format.space_after = Pt(4)
    rk = p_kicker.add_run("首届 openJiuwen 智能体创新大赛 · 复赛（全国 80 进 30）")
    set_run_font(rk, size=9.5, bold=True, color=RGBColor(0xD6, 0xE4, 0xFF))

    p_title = cell.add_paragraph()
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(5)
    rt = p_title.add_run("百家安（BaiJiaAn）复赛开发总计划书")
    set_run_font(rt, size=20, bold=True, color=COLOR_WHITE)

    p_sub = cell.add_paragraph()
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(0)
    rs = p_sub.add_run("做老百姓的 Agent —— 从守护空巢老人开始：不用打开，不用学，它懂你的日子")
    set_run_font(rs, size=10.5, color=RGBColor(0xEE, 0xF3, 0xFF))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)

    # Compact 2x4 metadata card
    meta = [
        ("参赛队伍", "百事可安队（三城协同）", "参赛赛道", "设备互联"),
        ("团队分工", "韦昊（队长·后端）｜杨海英（前端）｜谢政茹（硬件与文档）", "编制日期", "2026 年 12 月 4 日（v1.0）"),
        ("团队完工目标", "2026-12-20（全部功能、硬件、生态与视频齐备）", "官方截止", "2026-12-27 24:00（留 7 天缓冲）"),
    ]
    mt = doc.add_table(rows=len(meta), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    mt.autofit = False
    set_table_borders(mt, border_hex=HEX_BORDER)
    m_widths = [2.4, 6.9, 2.3, 5.0]
    for r_i, (k1, v1, k2, v2) in enumerate(meta):
        row = mt.rows[r_i]
        prevent_row_split(row)
        vals = [(k1, True), (v1, False), (k2, True), (v2, False)]
        for c_i, (txt, is_key) in enumerate(vals):
            c = row.cells[c_i]
            c.width = Cm(m_widths[c_i])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(c, HEX_SOFT_BG if is_key else "FFFFFF")
            set_cell_margins(c, top=70, bottom=70, left=95, right=95)
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            set_run_font(r, size=8.8, bold=is_key, color=COLOR_PRIMARY if is_key else COLOR_INK)

    sp2 = doc.add_paragraph()
    sp2.paragraph_format.space_before = Pt(0)
    sp2.paragraph_format.space_after = Pt(6)


def parse_and_build() -> None:
    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    doc = Document()

    # Core document metadata
    doc.core_properties.title = "百家安（BaiJiaAn）复赛开发总计划书"
    doc.core_properties.author = "百事可安队 · 韦昊"
    doc.core_properties.subject = "首届 openJiuwen 智能体创新大赛复赛开发总计划书"

    # A4 page setup
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.95)
    sec.bottom_margin = Cm(1.85)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    # Running header & footer (from page 2)
    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr_p.add_run("百家安（BaiJiaAn）复赛开发总计划书  ｜  百事可安队 · 2026-12-20 内部完工版")
    set_run_font(rh, size=8.2, color=COLOR_MUTED)
    add_p_bottom_border(hdr_p, color_hex=HEX_BORDER, sz="4")

    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(ftr_p)

    # First page footer
    fp_ftr = sec.first_page_footer.paragraphs[0]
    fp_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(fp_ftr)

    # Configure base Normal / Heading styles
    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10)
    normal.font.color.rgb = COLOR_BODY
    normal._element.get_or_add_rPr().append(
        parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="Microsoft YaHei" w:hAnsi="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/>')
    )

    h1_style = doc.styles["Heading 1"]
    h1_style.font.name = "Microsoft YaHei"
    h1_style.font.size = Pt(13.5)
    h1_style.font.bold = True
    h1_style.font.color.rgb = COLOR_PRIMARY

    h2_style = doc.styles["Heading 2"]
    h2_style.font.name = "Microsoft YaHei"
    h2_style.font.size = Pt(11.2)
    h2_style.font.bold = True
    h2_style.font.color.rgb = COLOR_INK

    add_cover_header(doc)

    # Skip top title + initial metadata blockquotes up to first "---"
    i = 0
    while i < len(lines) and lines[i].strip() != "---":
        i += 1
    i += 1

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Code block
        if stripped.startswith("```"):
            code_buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_buf.append(lines[i].rstrip())
                i += 1
            i += 1
            add_code_box(doc, code_buf)
            continue

        # Blockquote callout
        if stripped.startswith("> "):
            q_buf: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_line = lines[i].strip().lstrip(">").strip()
                if q_line:
                    q_buf.append(q_line)
                i += 1
            add_callout_box(doc, q_buf)
            continue

        # Markdown table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row_cells)
                i += 1
            add_styled_table(doc, headers, rows)
            continue

        # Heading 1 (##)
        if stripped.startswith("## "):
            p = doc.add_heading("", level=1)
            p.paragraph_format.space_before = Pt(13)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(stripped[3:].strip())
            set_run_font(r, size=13.5, bold=True, color=COLOR_PRIMARY)
            add_p_bottom_border(p, color_hex=HEX_H1_LINE, sz="10")
            i += 1
            continue

        # Heading 2 (###)
        if stripped.startswith("### "):
            p = doc.add_heading("", level=2)
            p.paragraph_format.space_before = Pt(9)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(stripped[4:].strip())
            set_run_font(r, size=11.0, bold=True, color=COLOR_INK)
            i += 1
            continue

        # Nested bullet ("  - ")
        if line.startswith("  - ") or line.startswith("   - "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.line_spacing = 1.32
            rb = p.add_run("▪ ")
            set_run_font(rb, size=9.0, color=COLOR_VIOLET)
            add_inline_formatted(p, stripped[2:].strip(), base_size=9.5, base_color=COLOR_BODY)
            i += 1
            continue

        # Top-level bullet ("- ")
        if stripped.startswith("- "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.35
            rb = p.add_run("● ")
            set_run_font(rb, size=8.0, color=COLOR_PRIMARY)
            add_inline_formatted(p, stripped[2:].strip(), base_size=9.8, base_color=COLOR_BODY)
            i += 1
            continue

        # Ordered list ("1. ")
        m_ol = re.match(r"^(\d+\.)\s+(.*)$", stripped)
        if m_ol:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(3.5)
            p.paragraph_format.line_spacing = 1.35
            rn = p.add_run(f"{m_ol.group(1)} ")
            set_run_font(rn, size=9.8, bold=True, color=COLOR_PRIMARY)
            add_inline_formatted(p, m_ol.group(2), base_size=9.8, base_color=COLOR_BODY)
            i += 1
            continue

        # Regular paragraph
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4.5)
        p.paragraph_format.line_spacing = 1.38
        add_inline_formatted(p, stripped, base_size=9.8, base_color=COLOR_BODY)
        i += 1

    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)
    print(f"Generated styled DOCX -> {DOCX_PATH} ({DOCX_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    parse_and_build()
