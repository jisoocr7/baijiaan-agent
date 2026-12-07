"""Build polished Word (.docx) onboarding guides for teammates from Markdown.

Usage:
    uv run python scripts/build_onboarding_docx.py
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_plan_docx as style  # noqa: E402


@dataclass(frozen=True)
class GuideSpec:
    md_path: Path
    docx_path: Path
    kicker: str
    title: str
    subtitle: str
    header_text: str
    meta_rows: list[tuple[str, str, str, str]]


GUIDES: list[GuideSpec] = [
    GuideSpec(
        md_path=ROOT / "docs" / "onboarding" / "杨海英_前端环境安装与开工指南.md",
        docx_path=ROOT / "docs" / "onboarding" / "杨海英_前端环境安装与开工指南.docx",
        kicker="首届 openJiuwen 智能体创新大赛 · 复赛三城协同开工包",
        title="百家安 · 前端环境安装与开工指南",
        subtitle="杨海英专属（前端 UI + 双模式演示台 + 视频剪辑） · 约 15 分钟装完直接开工",
        header_text="百家安（BaiJiaAn）前端环境安装与开工指南  ｜  杨海英专属",
        meta_rows=[
            ("适用成员", "杨海英（前端与视频）", "所属队伍", "百事可安队 · 设备互联"),
            ("是否需装 openJiuwen", "不需要（由队长后端统一运行）", "是否需配 API Key", "不需要（公网统一联调）"),
            ("核心对接文档", "docs/api_contract_v1.md", "内部完工目标", "2026-12-20（留 7 天缓冲）"),
        ],
    ),
    GuideSpec(
        md_path=ROOT / "docs" / "onboarding" / "谢政茹_硬件与文档环境安装与开工指南.md",
        docx_path=ROOT / "docs" / "onboarding" / "谢政茹_硬件与文档环境安装与开工指南.docx",
        kicker="首届 openJiuwen 智能体创新大赛 · 复赛三城协同开工包",
        title="百家安 · 硬件与文档环境安装与开工指南",
        subtitle="谢政茹专属（6 件硬件配网 + 实拍 + 生态与文档） · 极简环境快速就绪",
        header_text="百家安（BaiJiaAn）硬件与文档环境安装与开工指南  ｜  谢政茹专属",
        meta_rows=[
            ("适用成员", "谢政茹（硬件、生态与文档）", "所属队伍", "百事可安队 · 设备互联"),
            ("是否需装 openJiuwen", "主线不需要（仅提框架 Issue 可选）", "是否需配 API Key", "不需要（极简脚本直连后端）"),
            ("核心转发脚本", "edge_bridge.py（仅需 httpx）", "内部完工目标", "2026-12-20（留 7 天缓冲）"),
        ],
    ),
]


def add_guide_cover(doc: Document, spec: GuideSpec) -> None:
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    cell = banner.cell(0, 0)
    cell.width = Cm(16.6)
    style.set_cell_shading(cell, style.HEX_PRIMARY)
    style.set_cell_margins(cell, top=165, bottom=165, left=210, right=190)
    style.prevent_row_split(banner.rows[0])

    p_k = cell.paragraphs[0]
    p_k.paragraph_format.space_before = Pt(0)
    p_k.paragraph_format.space_after = Pt(4)
    rk = p_k.add_run(spec.kicker)
    style.set_run_font(rk, size=9.2, bold=True, color=RGBColor(0xD6, 0xE4, 0xFF))

    p_t = cell.add_paragraph()
    p_t.paragraph_format.space_before = Pt(0)
    p_t.paragraph_format.space_after = Pt(4)
    rt = p_t.add_run(spec.title)
    style.set_run_font(rt, size=18.5, bold=True, color=style.COLOR_WHITE)

    p_s = cell.add_paragraph()
    p_s.paragraph_format.space_before = Pt(0)
    p_s.paragraph_format.space_after = Pt(0)
    rs = p_s.add_run(spec.subtitle)
    style.set_run_font(rs, size=9.8, color=RGBColor(0xEE, 0xF3, 0xFF))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)

    mt = doc.add_table(rows=len(spec.meta_rows), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    mt.autofit = False
    style.set_table_borders(mt, border_hex=style.HEX_BORDER)
    m_widths = [3.4, 5.05, 2.95, 5.2]
    for r_i, (k1, v1, k2, v2) in enumerate(spec.meta_rows):
        row = mt.rows[r_i]
        style.prevent_row_split(row)
        vals = [(k1, True), (v1, False), (k2, True), (v2, False)]
        for c_i, (txt, is_key) in enumerate(vals):
            c = row.cells[c_i]
            c.width = Cm(m_widths[c_i])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            style.set_cell_shading(c, style.HEX_SOFT_BG if is_key else "FFFFFF")
            style.set_cell_margins(c, top=65, bottom=65, left=85, right=85)
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            style.set_run_font(r, size=8.6, bold=is_key, color=style.COLOR_PRIMARY if is_key else style.COLOR_INK)

    sp2 = doc.add_paragraph()
    sp2.paragraph_format.space_before = Pt(0)
    sp2.paragraph_format.space_after = Pt(5)


def build_guide(spec: GuideSpec) -> None:
    lines = spec.md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()

    doc.core_properties.title = spec.title
    doc.core_properties.author = "百事可安队 · 韦昊"
    doc.core_properties.subject = spec.subtitle

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.95)
    sec.bottom_margin = Cm(1.85)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr_p.add_run(spec.header_text)
    style.set_run_font(rh, size=8.2, color=style.COLOR_MUTED)
    style.add_p_bottom_border(hdr_p, color_hex=style.HEX_BORDER, sz="4")

    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style.add_page_number_field(ftr_p)

    fp_ftr = sec.first_page_footer.paragraphs[0]
    fp_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style.add_page_number_field(fp_ftr)

    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10)
    normal.font.color.rgb = style.COLOR_BODY
    normal._element.get_or_add_rPr().append(
        parse_xml(
            f'<w:rFonts {nsdecls("w")} w:ascii="Microsoft YaHei" '
            'w:hAnsi="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/>'
        )
    )

    add_guide_cover(doc, spec)

    # Skip only the top H1 ("# ...") and render the opening callout + all sections
    i = 0
    if lines and lines[0].lstrip().startswith("# "):
        i = 1

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("```"):
            code_buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_buf.append(lines[i].rstrip())
                i += 1
            i += 1
            style.add_code_box(doc, code_buf)
            continue

        if stripped.startswith("> "):
            q_buf: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_line = lines[i].strip().lstrip(">").strip()
                if q_line:
                    q_buf.append(q_line)
                i += 1
            style.add_callout_box(doc, q_buf)
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row_cells)
                i += 1
            style.add_styled_table(doc, headers, rows)
            continue

        if stripped.startswith("## "):
            p = doc.add_heading("", level=1)
            p.paragraph_format.space_before = Pt(9.5)
            p.paragraph_format.space_after = Pt(4.5)
            p.paragraph_format.keep_with_next = True
            style.add_inline_formatted(p, stripped[3:].strip(), base_size=13.0, base_color=style.COLOR_PRIMARY, base_bold=True)
            style.add_p_bottom_border(p, color_hex=style.HEX_H1_LINE, sz="10")
            i += 1
            continue

        if stripped.startswith("### "):
            p = doc.add_heading("", level=2)
            p.paragraph_format.space_before = Pt(7)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = True
            style.add_inline_formatted(p, stripped[4:].strip(), base_size=10.8, base_color=style.COLOR_INK, base_bold=True)
            i += 1
            continue

        if line.startswith("   - ") or line.startswith("  - "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.28
            rb = p.add_run("▪ ")
            style.set_run_font(rb, size=9.0, color=style.COLOR_VIOLET)
            style.add_inline_formatted(p, stripped[2:].strip(), base_size=9.4, base_color=style.COLOR_BODY)
            i += 1
            continue

        if stripped.startswith("- "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(1.2)
            p.paragraph_format.space_after = Pt(2.4)
            p.paragraph_format.line_spacing = 1.28
            rb = p.add_run("● ")
            style.set_run_font(rb, size=8.0, color=style.COLOR_PRIMARY)
            style.add_inline_formatted(p, stripped[2:].strip(), base_size=9.5, base_color=style.COLOR_BODY)
            i += 1
            continue

        m_ol = re.match(r"^(\d+\.)\s+(.*)$", stripped)
        if m_ol:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(1.2)
            p.paragraph_format.space_after = Pt(2.4)
            p.paragraph_format.line_spacing = 1.28
            rn = p.add_run(f"{m_ol.group(1)} ")
            style.set_run_font(rn, size=9.5, bold=True, color=style.COLOR_PRIMARY)
            style.add_inline_formatted(p, m_ol.group(2), base_size=9.5, base_color=style.COLOR_BODY)
            i += 1
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.35
        style.add_inline_formatted(p, stripped, base_size=9.6, base_color=style.COLOR_BODY)
        i += 1

    spec.docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(spec.docx_path)
    print(f"Generated styled DOCX -> {spec.docx_path} ({spec.docx_path.stat().st_size} bytes)")


def main() -> None:
    for spec in GUIDES:
        build_guide(spec)


if __name__ == "__main__":
    main()
