"""Build the FINAL deterministic DIY Hardware Procurement & Implementation Guide (.docx + .md).

Plan locked by Team BaiShiKeAn:
- Only 1 finished 3C-certified product for 220V AC safety: Xiaomi Smart Plug 3 (Wi-Fi, no gateway)
- Everything else 100% open-source zero-solder DIY:
  * DIY XiaoZhi ESP32-S3-N16R8 voice terminal (aligned with Bilibili BV1tuVfzbEWz)
  * DIY ESP32-C3 multi-sensor hub (HLK-LD2410C radar + MC-38 door switch + red SOS button)
- Zero Xiaomi gateway (saves ¥446.9+), zero DuPont wire duplicate purchase, verified live Taobao links.

Usage:
    uv run python scripts/build_final_diy_hardware_docx.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_plan_docx as style  # noqa: E402

OUT_DIR = ROOT / "docs" / "onboarding"
DOCX_PATH = OUT_DIR / "百家安_硬件DIY确定版采购与实施指南.docx"
MD_PATH = OUT_DIR / "百家安_硬件DIY确定版采购与实施指南.md"

COLOR_RED = RGBColor(0xB8, 0x20, 0x2A)
COLOR_GREEN = RGBColor(0x0A, 0x7A, 0x53)
COLOR_LINK = RGBColor(0x1D, 0x4E, 0xD8)
HEX_RED_BG = "FEECEF"
HEX_GREEN_BG = "E8F8F1"
HEX_AMBER_BG = "FFF7E6"
HEX_AMBER_BAR = "D97706"
HEX_BLUE_BG = "EEF4FF"


BUY_ITEMS = [
    {
        "id": "①",
        "tag": "唯一成品\n220V强电",
        "tag_kind": "red",
        "name": "小米米家智能插座 3（ZNCZ301KK）",
        "purpose": "安全监测 220V 烧水/家电实时功率基线（Wi-Fi 直连，无需网关）",
        "sku": "小米智能插座3（主图带电量/功率统计）",
        "qty": "1 个",
        "price": "¥52.9\n(原¥56.9免邮)",
        "diff": "★☆☆☆☆（极低）",
        "time": "约 1–1.5 小时（配网 + HA 读功率 + 连云端）",
        "shop": "米粉优选正品智能设备（淘宝 4.7分，沿用原链接）",
        "links": [
            ("主推荐现货链接", "https://item.taobao.com/item.htm?id=839356298933&skuId=5604709325146"),
            ("备用链接（¥58.8）", "https://item.taobao.com/item.htm?id=1041017069560"),
        ],
    },
    {
        "id": "②",
        "tag": "DIY自制\n免焊全套",
        "tag_kind": "green",
        "name": "开源小智 AI ESP32-S3-N16R8 免焊散件套件",
        "purpose": "自制老人端语音陪伴终端（与 B 站 28.2 万播放教程同款 YD-ESP32-S3 主板！）",
        "sku": "选「0.91寸OLED-N16R8-散件」+ USB线「默认不配」+ 电池板「不需要」；官方图文已确认全套排针已焊免动烙铁，内含主板+0.91屏+INMP441麦+MAX98357功放+喇叭+3按键+2块400孔面包板+盒装跳线！",
        "qty": "1 套",
        "price": "¥69\n(+运费¥6=¥75)",
        "diff": "★★★☆☆（中等）",
        "time": "约 2–3 小时（照 B 站插线 1h + 烧录配网 + MCP 对接）",
        "shop": "源地工作室 VCC GND studio（4.8分/99.5%好评，沿用原链接）",
        "links": [
            ("小智免焊散件套件链接", "https://item.taobao.com/item.htm?id=879338751752&skuId=5763116369428"),
        ],
    },
    {
        "id": "③",
        "tag": "DIY自制\n直省网关",
        "tag_kind": "green",
        "name": "有线磁控干簧管门磁开关（300mm 引线）",
        "purpose": "感知老人是否正常出门/归家，直插 ESP32-C3 引脚上报，省掉 ¥446 网关",
        "sku": "单一规格（直接拍即可）",
        "qty": "1 套",
        "price": "¥6.23\n(免运费)",
        "diff": "★☆☆☆☆（极低）",
        "time": "约 15 分钟（2 根线直插 GPIO6/GND，固件已写好）",
        "shop": "深圳市优信电子科技有限公司（4.9分，以下 4–5 件同店合单！）",
        "links": [
            ("优信电子·有线门磁链接", "https://item.taobao.com/item.htm?id=559253594242"),
        ],
    },
    {
        "id": "④A",
        "tag": "DIY自制\n已焊排针",
        "tag_kind": "green",
        "name": "海凌科 HLK-LD2410C 毫米波存在感应模块",
        "purpose": "读取底层人体能量值，实测演示“在位感知 + 传感器假在线自检”",
        "sku": "选「LD2410C雷达感应模块」（已焊 5 脚排针；注意勿选错旁边的 LD2410C-P）",
        "qty": "1 个",
        "price": "¥18.69\n(免运费)",
        "diff": "★★☆☆☆（较低）",
        "time": "约 30–45 分钟（插 4 根杜邦线 + 串口验证能量值）",
        "shop": "深圳市优信电子科技有限公司（同店合单，沿用原链接）",
        "links": [
            ("优信电子·HLK-LD2410C 链接", "https://item.taobao.com/item.htm?id=704701002325&skuId=6132815089886"),
        ],
    },
    {
        "id": "④B",
        "tag": "DIY自制\n已焊排针",
        "tag_kind": "green",
        "name": "ESP32-C3 开发板（一板三用采集核心）",
        "purpose": "一板同时接 ④A 雷达 + ③ 门磁 + ⑤ SOS 键，Wi-Fi 直连阿里云公网后端（固件已写好）",
        "sku": "选「ESP32-C3开发板_简约版_焊接」（只买 1 块！务必选带 _焊接 后缀，免动烙铁）",
        "qty": "1 块",
        "price": "¥13.23\n(免运费)",
        "diff": "★★☆☆☆（较低）",
        "time": "约 40–60 分钟（Arduino 填 Wi-Fi 密码一键烧录现成固件）",
        "shop": "深圳市优信电子科技有限公司（同店合单，沿用原链接）",
        "links": [
            ("优信电子·ESP32-C3 简约版_焊接链接", "https://item.taobao.com/item.htm?id=963968745443&skuId=5902293825600"),
        ],
    },
    {
        "id": "⑤",
        "tag": "DIY自制\n已焊排针",
        "tag_kind": "green",
        "name": "大按键开关模块（物理紧急求助 / CO 安全测试）",
        "purpose": "按一下安全触发 Tier-0 高危 0 token 毫秒级直达告警（严禁使用真燃气测试）",
        "sku": "选「红色 红色帽」（3 脚已焊排针，直插杜邦线）",
        "qty": "1 个",
        "price": "¥1.38\n(合单免邮)",
        "diff": "★☆☆☆☆（极低）",
        "time": "约 10 分钟（插 3 根杜邦线，按下测飞书紧急卡片）",
        "shop": "深圳市优信电子科技有限公司（同店合单，沿用原链接）",
        "links": [
            ("优信电子·大按键模块链接", "https://item.taobao.com/item.htm?id=564674095028"),
        ],
    },
    {
        "id": "⑥",
        "tag": "可选保险\n推荐顺带",
        "tag_kind": "blue",
        "name": "备用 INMP441 全向数字麦克风模块（已焊排针）",
        "purpose": "B 站教程 UP 主实测提醒该麦克风较脆弱易碰损，花 6 块钱同店顺手备 1 个防翻车",
        "sku": "选「INMP441麦克风模块_焊接推荐」（已焊排针）",
        "qty": "1 个\n(可选)",
        "price": "¥6.83\n(免运费)",
        "diff": "★☆☆☆☆（零额外耗时）",
        "time": "0 分钟（仅作热备件，原配麦损坏时 1 分钟拔插替换）",
        "shop": "深圳市优信电子科技有限公司（同店合单免邮，新核验现货）",
        "links": [
            ("优信电子·备用 INMP441 链接", "https://item.taobao.com/item.htm?id=930040367194&skuId=6136860516663"),
        ],
    },
]


DROP_ROWS = [
    ["小米智能多模网关 2（第三方现货）", "¥446.90", "门磁与求助键改用 ESP32-C3 DIY，家里无米家蓝牙设备，完全无需网关，立省 ¥446.9！"],
    ["小米米家门窗传感器 2（蓝牙版）", "¥49.00", "需依赖多模网关且绑定米家生态，改用 ¥6.23 有线干簧管直连 ESP32-C3。"],
    ["小米无线开关（蓝牙版）", "¥39.00", "需依赖多模网关，改用 ¥1.38 红色大按键直连 ESP32-C3，外观更像实体求助键。"],
    ["征辰科技 萌兔成品小智（开源版）", "¥99.00", "客服明确表示二次开发不提供板型和教程，改用 ¥69 源地标准免焊 DIY 套件可控度高十倍。"],
    ["重复的 ESP32-C3 开发板_经典版_焊接", "¥17.64", "购物车里与 ¥13.23 简约版重复了，只留 1 块 ¥13.23 简约版_焊接 即可一板三用。"],
]


TUTORIAL_LINKS = [
    ("B 站保姆级 DIY 视频教程（UP主：闪电蘑菇，28.2万播放，23分钟全流程）", "https://www.bilibili.com/video/BV1tuVfzbEWz/"),
    ("开源小智官方飞书图文文档与面包板接线图", "https://ccnphfhqs21z.feishu.cn/wiki/EH6wwrgvNiU7aykr7HgclP09nCh"),
    ("开源小智 GitHub 官方仓库（78/xiaozhi-esp32）", "https://github.com/78/xiaozhi-esp32"),
    ("开源小智官网在线一键烧录与最新固件下载", "https://xiaozhi.me/docs"),
]


def add_hyperlink(paragraph, text: str, url: str, font_size: float = 8.1, bold: bool = False) -> None:
    part = paragraph.part
    r_id = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")

    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Microsoft YaHei")
    rFonts.set(qn("w:hAnsi"), "Microsoft YaHei")
    rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    rPr.append(rFonts)

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1D4ED8")
    rPr.append(color)

    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)

    if bold:
        rPr.append(OxmlElement("w:b"))

    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(font_size * 2)))
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), str(int(font_size * 2)))
    rPr.append(sz)
    rPr.append(szCs)

    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def add_section_h1(doc: Document, text: str) -> None:
    p = doc.add_heading("", level=1)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    style.set_run_font(r, size=12.0, bold=True, color=style.COLOR_PRIMARY)
    style.add_p_bottom_border(p, color_hex=style.HEX_H1_LINE, sz="10")


def add_section_h2(doc: Document, text: str) -> None:
    p = doc.add_heading("", level=2)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    style.set_run_font(r, size=10.2, bold=True, color=style.COLOR_INK)


def add_cover(doc: Document) -> None:
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    cell = banner.cell(0, 0)
    cell.width = Cm(16.6)
    style.set_cell_shading(cell, style.HEX_PRIMARY)
    style.set_cell_margins(cell, top=110, bottom=110, left=185, right=175)
    style.prevent_row_split(banner.rows[0])

    pk = cell.paragraphs[0]
    pk.paragraph_format.space_before = Pt(0)
    pk.paragraph_format.space_after = Pt(3)
    rk = pk.add_run("百事可安队 · 百家安（BaiJiaAn）复赛最终确定版硬件方案  ｜  2026-12-08 实时核验")
    style.set_run_font(rk, size=8.8, bold=True, color=RGBColor(0xD6, 0xE4, 0xFF))

    pt = cell.add_paragraph()
    pt.paragraph_format.space_before = Pt(0)
    pt.paragraph_format.space_after = Pt(4)
    rt = pt.add_run("硬件 DIY 确定版采购清单与实操实施指南")
    style.set_run_font(rt, size=16.0, bold=True, color=style.COLOR_WHITE)

    ps = cell.add_paragraph()
    ps.paragraph_format.space_before = Pt(0)
    ps.paragraph_format.space_after = Pt(0)
    rs = ps.add_run("唯一 3C 强电成品插座 + 两大开源免焊 DIY 节点（小智 S3 语音盒 + C3 传感盒） · 总价约 ¥167–174")
    style.set_run_font(rs, size=8.8, color=RGBColor(0xEE, 0xF3, 0xFF))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)

    # Callout box
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    c = tbl.cell(0, 0)
    c.width = Cm(16.6)
    style.set_cell_shading(c, HEX_AMBER_BG)
    style.set_cell_margins(c, top=65, bottom=65, left=130, right=120)
    c._tc.get_or_add_tcPr().append(
        parse_xml(
            f"""
            <w:tcBorders {nsdecls("w")}>
                <w:left w:val="single" w:sz="22" w:space="0" w:color="{HEX_AMBER_BAR}"/>
                <w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>
            </w:tcBorders>
            """
        )
    )
    style.prevent_row_split(tbl.rows[0])
    notes = [
        "**方案定稿说明**：彻底砍掉 ¥446.9 小米多模网关、米家蓝牙门磁/按钮和无教程成品小智！除 220V 强电插座按安全红线买 3C 成品外，其余全部采用**开源免焊 DIY**，整套总价从 ~¥720 压至 **约 ¥167（加备用麦 ¥174）**。",
        "**免焊核验确认**：今日实查源地工作室小智散件套件官方图文，已明确确认**「全部配件排针与接口均已焊好，免动烙铁，自带 2 块 400 孔面包板与跳线」**，且主板型号（YD-ESP32-S3 N16R8）与 B 站 28.2 万播放保姆级教程完全一致！",
        "**复用免买提示**：已有杜邦线、Type-C 数据线、电脑和旧手机均直接复用（不再购买杜邦线）；文中所有蓝色链接均可 **Ctrl + 点击**直达淘宝或 B 站原页。",
    ]
    for idx, line in enumerate(notes):
        p = c.paragraphs[0] if idx == 0 else c.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.5 if idx < len(notes) - 1 else 0)
        p.paragraph_format.line_spacing = 1.18
        style.add_inline_formatted(p, line, base_size=8.5, base_color=style.COLOR_INK)


def add_buy_table(doc: Document) -> None:
    tbl = doc.add_table(rows=1 + len(BUY_ITEMS) + 1, cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    style.set_table_borders(tbl)
    col_widths = [1.95, 6.50, 2.05, 6.10]

    headers = ["编号与类型", "精准型号、用途与选 SKU 提示", "数量 / 实测价", "店铺与可点击淘宝链接"]
    hdr_row = tbl.rows[0]
    style.repeat_header_row(hdr_row)
    style.prevent_row_split(hdr_row)
    for ci, htxt in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Cm(col_widths[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        style.set_cell_shading(cell, style.HEX_PRIMARY)
        style.set_cell_margins(cell, top=60, bottom=60, left=70, right=70)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        if ci == 2:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(htxt)
        style.set_run_font(r, size=8.5, bold=True, color=style.COLOR_WHITE)

    for ri, item in enumerate(BUY_ITEMS):
        row = tbl.rows[ri + 1]
        style.prevent_row_split(row)
        bg = "FFFFFF" if ri % 2 == 0 else style.HEX_ZEBRA

        # Col 0
        c0 = row.cells[0]
        c0.width = Cm(col_widths[0])
        c0.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        if item["tag_kind"] == "red":
            style.set_cell_shading(c0, HEX_RED_BG)
            tc = COLOR_RED
        elif item["tag_kind"] == "green":
            style.set_cell_shading(c0, HEX_GREEN_BG)
            tc = COLOR_GREEN
        else:
            style.set_cell_shading(c0, HEX_BLUE_BG)
            tc = style.COLOR_PRIMARY
        style.set_cell_margins(c0, top=40, bottom=40, left=55, right=55)
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_before = Pt(0)
        p0.paragraph_format.space_after = Pt(2)
        r0 = p0.add_run(f"器件 {item['id']}")
        style.set_run_font(r0, size=9.0, bold=True, color=style.COLOR_INK)
        p0b = c0.add_paragraph()
        p0b.paragraph_format.space_before = Pt(0)
        p0b.paragraph_format.space_after = Pt(0)
        p0b.paragraph_format.line_spacing = 1.18
        r0b = p0b.add_run(item["tag"])
        style.set_run_font(r0b, size=7.8, bold=True, color=tc)

        # Col 1
        c1 = row.cells[1]
        c1.width = Cm(col_widths[1])
        c1.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        style.set_cell_shading(c1, bg)
        style.set_cell_margins(c1, top=40, bottom=40, left=62, right=62)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(1.2)
        p1.paragraph_format.line_spacing = 1.13
        r1 = p1.add_run(item["name"])
        style.set_run_font(r1, size=8.4, bold=True, color=style.COLOR_INK)

        p1p = c1.add_paragraph()
        p1p.paragraph_format.space_before = Pt(0)
        p1p.paragraph_format.space_after = Pt(1.2)
        p1p.paragraph_format.line_spacing = 1.13
        r1pl = p1p.add_run("用途：")
        style.set_run_font(r1pl, size=7.8, bold=True, color=style.COLOR_MUTED)
        r1pv = p1p.add_run(item["purpose"])
        style.set_run_font(r1pv, size=7.8, color=style.COLOR_BODY)

        p1s = c1.add_paragraph()
        p1s.paragraph_format.space_before = Pt(0)
        p1s.paragraph_format.space_after = Pt(1.2)
        p1s.paragraph_format.line_spacing = 1.13
        r1sl = p1s.add_run("拍选 SKU：")
        style.set_run_font(r1sl, size=7.8, bold=True, color=style.COLOR_PRIMARY)
        r1sv = p1s.add_run(item["sku"])
        style.set_run_font(r1sv, size=7.8, color=style.COLOR_BODY)

        p1d = c1.add_paragraph()
        p1d.paragraph_format.space_before = Pt(0)
        p1d.paragraph_format.space_after = Pt(0)
        p1d.paragraph_format.line_spacing = 1.13
        r1dl = p1d.add_run("开发难度 / 耗时：")
        style.set_run_font(r1dl, size=7.8, bold=True, color=RGBColor(0xB4, 0x53, 0x09) if "★★★" in item["diff"] else COLOR_GREEN)
        r1dv = p1d.add_run(f"{item['diff']} ｜ {item['time']}")
        style.set_run_font(r1dv, size=7.8, bold=True if "★★★" in item["diff"] else False, color=RGBColor(0x92, 0x40, 0x0E) if "★★★" in item["diff"] else style.COLOR_INK)

        # Col 2
        c2 = row.cells[2]
        c2.width = Cm(col_widths[2])
        c2.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        style.set_cell_shading(c2, bg)
        style.set_cell_margins(c2, top=40, bottom=40, left=38, right=38)
        p2 = c2.paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(2)
        r2q = p2.add_run(item["qty"])
        style.set_run_font(r2q, size=8.5, bold=True, color=style.COLOR_INK)
        p2p = c2.add_paragraph()
        p2p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2p.paragraph_format.space_before = Pt(0)
        p2p.paragraph_format.space_after = Pt(0)
        p2p.paragraph_format.line_spacing = 1.15
        r2p = p2p.add_run(item["price"])
        style.set_run_font(r2p, size=8.2, bold=True, color=COLOR_GREEN if item["tag_kind"] == "green" else style.COLOR_PRIMARY)

        # Col 3
        c3 = row.cells[3]
        c3.width = Cm(col_widths[3])
        c3.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        style.set_cell_shading(c3, bg)
        style.set_cell_margins(c3, top=40, bottom=40, left=60, right=60)
        p3 = c3.paragraphs[0]
        p3.paragraph_format.space_before = Pt(0)
        p3.paragraph_format.space_after = Pt(2)
        p3.paragraph_format.line_spacing = 1.18
        r3sl = p3.add_run("店铺：")
        style.set_run_font(r3sl, size=8.0, bold=True, color=style.COLOR_INK)
        r3sv = p3.add_run(item["shop"])
        style.set_run_font(r3sv, size=8.0, color=style.COLOR_BODY)

        for li, (lbl, url) in enumerate(item["links"]):
            pl = c3.add_paragraph()
            pl.paragraph_format.space_before = Pt(0)
            pl.paragraph_format.space_after = Pt(1.5 if li < len(item["links"]) - 1 else 0)
            pl.paragraph_format.line_spacing = 1.15
            rl = pl.add_run(f"▸ {lbl}：")
            style.set_run_font(rl, size=7.8, bold=True, color=style.COLOR_INK)
            pl.add_run().add_break()
            add_hyperlink(pl, url, url, font_size=7.5)

    # Summary row
    srow = tbl.rows[-1]
    style.prevent_row_split(srow)
    merged = srow.cells[0].merge(srow.cells[3])
    merged.width = Cm(sum(col_widths))
    style.set_cell_shading(merged, HEX_GREEN_BG)
    style.set_cell_margins(merged, top=70, bottom=70, left=100, right=100)
    ps = merged.paragraphs[0]
    ps.paragraph_format.space_before = Pt(0)
    ps.paragraph_format.space_after = Pt(0)
    ps.paragraph_format.line_spacing = 1.2
    style.add_inline_formatted(
        ps,
        "**最终总计**：必买核心 6 件（①–⑤，3 家店）= **¥167.43（约 ¥167）** ｜ 加 ⑥ 备用麦 = **¥174.26（约 ¥174）** ｜ 全套累计开发联调耗时仅 **约 4.5–7 小时**（分 3 批轻松完成，立省 **¥545+**）！",
        base_size=8.6,
        base_color=COLOR_GREEN,
    )


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.45)
    p.paragraph_format.first_line_indent = Cm(-0.32)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.24
    rb = p.add_run("•  ")
    style.set_run_font(rb, size=8.8, bold=True, color=style.COLOR_PRIMARY)
    style.add_inline_formatted(p, text, base_size=8.8, base_color=style.COLOR_BODY)


def add_link_bullet(doc: Document, label: str, url: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.45)
    p.paragraph_format.first_line_indent = Cm(-0.32)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.2)
    p.paragraph_format.line_spacing = 1.2
    rb = p.add_run("▸  ")
    style.set_run_font(rb, size=8.5, bold=True, color=style.COLOR_PRIMARY)
    rl = p.add_run(f"{label}：")
    style.set_run_font(rl, size=8.6, bold=True, color=style.COLOR_INK)
    add_hyperlink(p, url, url, font_size=8.1)


def build_docx() -> None:
    doc = Document()
    doc.core_properties.title = "百家安 · 硬件 DIY 确定版采购清单与实操实施指南"
    doc.core_properties.author = "百事可安队 · 韦昊"
    doc.core_properties.subject = "最终确定版开源零焊接 DIY 硬件方案与实时核验淘宝链接"

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.45)
    sec.bottom_margin = Cm(1.45)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr_p.add_run("百家安（BaiJiaAn）硬件 DIY 确定版采购与实施指南  ｜  百事可安队内部执行版")
    style.set_run_font(rh, size=8.0, color=style.COLOR_MUTED)
    style.add_p_bottom_border(hdr_p, color_hex=style.HEX_BORDER, sz="4")

    for ftr in (sec.footer.paragraphs[0], sec.first_page_footer.paragraphs[0]):
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        style.add_page_number_field(ftr)

    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(9.2)
    normal.font.color.rgb = style.COLOR_BODY
    normal._element.get_or_add_rPr().append(
        parse_xml(
            f'<w:rFonts {nsdecls("w")} w:ascii="Microsoft YaHei" '
            'w:hAnsi="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/>'
        )
    )

    add_cover(doc)

    # Section 1
    add_section_h1(doc, "一、确定版最终采购清单（3 家店一次性买齐，全链路实时核验有货）")
    add_buy_table(doc)

    # Section 2 (start cleanly on Page 3 so the 5-row delete table is never split across pages)
    doc.add_page_break()
    add_section_h1(doc, "二、原购物车直接删掉的 5 件商品（立省 ¥545+，彻底摆脱小米绑定）")
    style.add_styled_table(
        doc,
        ["建议从购物车删除的商品", "原参考价", "删除原因与替代方案"],
        DROP_ROWS,
    )

    # Section 3
    add_section_h1(doc, "三、两大开源 DIY 节点实操教程与避坑手册")

    add_section_h2(doc, "3.1 节点 A：自制开源小智 ESP32-S3 语音终端（对照 B 站 28.2 万播放教程）")
    for lbl, url in TUTORIAL_LINKS:
        add_link_bullet(doc, lbl, url)
    add_bullet(doc, "**面包板拼接技巧**：两块 400 孔面包板并排插 `YD-ESP32-S3` 宽板时，把中间多余的一条正负极电源轨拆掉即可严丝合缝。")
    add_bullet(doc, "**双 Type-C 口避坑**：ESP32-S3 板上有两个 Type-C 口，通常只有标 `UART / COM` 的口能传数据烧录；电脑识别不到串口时换插另一个口，并确保使用**数据线**而非纯充电线。")
    add_bullet(doc, "**固件选择与烧录**：访问官网一键烧录，务必选择 **「0.91 寸 OLED 面包板固件」**，烧录完手机连热点配网即可对话。")
    add_bullet(doc, "**麦克风防损与喇叭消噪**：`INMP441` 麦克风插拔务必先断电，防止排针误碰背面金属壳短路；若喇叭有电流杂音，检查 GND 共地或按 UP 主评论微调功放跳线。")

    doc.add_page_break()
    add_section_h2(doc, "3.2 节点 B：自制 ESP32-C3 多传感器采集盒（一板三用，固件已写好直接烧录）")
    add_bullet(doc, "**直连公网云端**：本队已在仓库 `hardware/esp32_c3_sensor_hub/` 写好零第三方库依赖的 Arduino 固件 `baijiaan_esp32_c3.ino` 与接线说明 `README.md`，填入 Wi-Fi 密码一键烧录即可直连阿里云 `http://47.110.151.209:8000`，**完全不需要网关**。")
    style.add_styled_table(
        doc,
        ["连接模块", "模块引脚", "接 ESP32-C3 引脚", "在百家安中的演示作用"],
        [
            ["HLK-LD2410C 毫米波雷达", "VCC / GND / TX / RX", "5V / GND / GPIO4 / GPIO5", "实时人体存在检测 + 演示「在线≠在工作」假在线自检"],
            ["有线磁控门磁（MC-38）", "两根引线（无正负）", "GPIO6 / GND", "检测开门/出门状态，免去 ¥49 米家蓝牙门磁与网关"],
            ["红色大按键模块（SOS）", "OUT / VCC / GND", "GPIO7 / 3V3 / GND", "一键安全触发 Tier-0 高危 0 token 毫秒级直达告警"],
        ],
    )

    # Section 4
    add_section_h1(doc, "四、分批轻量联调顺序 & 答辩核心口径（彻底回击“小米拼装”质疑）")
    style.add_styled_table(
        doc,
        ["联调批次", "硬件范围", "难度与预计耗时", "验证闭环目标（云端后端 47.110.151.209:8000 已 24h 在线）"],
        [
            ["第 1 批<br>最稳先通", "米家智能插座 3（¥52.9）", "★☆☆☆☆<br>约 1–1.5h", "用台灯/电水壶测出实时功率 → 跑通「早间未烧水异常 → 问老人（起晚了撤警 / 没回应升级 / 离线报设备故障）→ 飞书实时推送」。"],
            ["第 2 批<br>硬件解耦", "ESP32-C3 + 雷达 + 门磁 + SOS 键（~¥39）", "★★☆☆☆<br>约 1.5–2.5h", "插杜邦线一键烧录现成固件 → 验证跨品牌异构硬件直连云端、Tier-0 高危 5ms 直达与传感器假在线自检。"],
            ["第 3 批<br>语音升华", "源地开源小智 S3 DIY 套件（¥75）", "★★★☆☆<br>约 2–3h", "照 B 站 23 分钟视频免焊拼装出声 → 对接百家安 MCP / 语音交互，同时保留网页端「小安」语音作为双保险兜底。"],
        ],
    )
    add_bullet(doc, "**答辩口径 1（硬件解耦、拒绝绑死小米）**：我们同时跑通「存量 Wi-Fi 插座（Home Assistant）」与「自制 39 元无网关 ESP32-C3 传感盒 + 75 元开源小智 S3 语音盒」两条异构路径，证明普通老百姓家里哪怕是旧杂牌家电也能百元级接入，绝非小米全家桶拼装。")
    add_bullet(doc, "**答辩口径 2（智能体守护 ≠ 死板规则联动）**：传统智能家居只会按固定时间狂推告警造成误报疲劳；《百家安》用 `openJiuwen Workflow` 实现「先温和确认本人 → 听懂起晚了自动撤警修正基线 / 遇险词直跳最高级 / 区分设备卡死与人员异常」，外加反诈降温与提示词注入护栏。")
    add_bullet(doc, "**答辩口径 3（生态反哺实绩）**：团队已把通用物联网连接器 `home-assistant-iot-connector` 与分级守护技能 `confirm-then-escalate-skill` 发布至 openJiuwen Agentic Hub，并向官方 `openJiuwen-ai/agent-core` 提交 3 个实测复现的工程 Issue（#3454 / #3455 / #3456）。")

    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)
    print(f"Generated final DIY DOCX -> {DOCX_PATH} ({DOCX_PATH.stat().st_size} bytes)")


def build_md() -> None:
    lines = [
        "# 百家安（BaiJiaAn）硬件 DIY 确定版采购清单与实操实施指南",
        "",
        "> **最终拍板路线**：唯一 3C 强电成品插座（¥52.9）+ 两大开源免焊 DIY 硬件节点（源地小智 S3 套件 ¥75 + 优信电子 ESP32-C3 传感盒 ¥39.5），彻底砍掉 ¥446.9 小米多模网关，**总预算约 ¥167（加备用 INMP441 麦克风约 ¥174）**！",
        "> **实时核验日期**：2026-12-08（全部沿用已加购现货链接，源地套件图文已确认全排针已焊免烙铁、含 2×400 孔面包板与跳线；不含杜邦线）。",
        "",
        "---",
        "",
        "## 一、确定版最终采购清单（3 家店一次性买齐）",
        "",
        "| 编号 | 器件名称 | 拍选 SKU 与核心说明 | 开发难度 / 耗时 | 数量 | 实测价 | 店铺与淘宝链接 |",
        "|---|---|---|---|---|---:|---|",
    ]
    for it in BUY_ITEMS:
        link_md = "<br>".join(f"[{lbl}]({url})" for lbl, url in it["links"])
        price_flat = it["price"].replace("\n", " ")
        qty_flat = it["qty"].replace("\n", " ")
        lines.append(
            f"| {it['id']}（{it['tag'].replace(chr(10), '·')}） | **{it['name']}** | {it['purpose']}；{it['sku']} | {it['diff']}<br>{it['time']} | {qty_flat} | **{price_flat}** | {it['shop']}<br>{link_md} |"
        )
    lines.extend(
        [
            "",
            "- **必买核心 6 件（①–⑤）合计**：**¥167.43（约 ¥167）**",
            "- **保险版（加 ⑥ 备用 INMP441 麦克风）合计**：**¥174.26（约 ¥174）**",
            "- **全套硬件累计开发联调耗时**：**约 4.5–7 小时**（第 1 批插座 1–1.5h + 第 2 批 C3 传感盒 1.5–2.5h + 第 3 批 DIY 小智 2–3h，全程免焊）",
            "",
            "---",
            "",
            "## 二、从原购物车直接删掉的 5 件商品（立省 ¥545+）",
            "",
            "| 建议删除的商品 | 原参考价 | 删除原因与替代方案 |",
            "|---|---:|---|",
        ]
    )
    for row in DROP_ROWS:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} |")
    lines.extend(
        [
            "",
            "---",
            "",
            "## 三、开源小智 DIY 保姆级参考链接（对照 B 站 28.2 万播放教程）",
            "",
        ]
    )
    for lbl, url in TUTORIAL_LINKS:
        lines.append(f"- **{lbl}**：{url}")
    lines.extend(
        [
            "",
            "### 避坑要点",
            "1. 两块 400 孔面包板拼接插 `YD-ESP32-S3` 时，拆掉中间多余的一条正负极电源轨即可对齐；",
            "2. ESP32-S3 双 Type-C 口中通常只有 `UART/COM` 口支持烧录，识别不到串口时换插另一口并使用数据线；",
            "3. 官网一键烧录务必选 **「0.91 寸 OLED 面包板固件」**；",
            "4. `INMP441` 麦克风插拔务必断电，避免触碰金属壳短路。",
            "",
            "### ESP32-C3 多传感器采集盒接线速查（固件见 `hardware/esp32_c3_sensor_hub/baijiaan_esp32_c3.ino`）",
            "- `HLK-LD2410C`：VCC→5V，GND→GND，TX→GPIO4，RX→GPIO5",
            "- `有线门磁 MC-38`：两根引线接 GPIO6 与 GND",
            "- `红色大按键 SOS`：OUT→GPIO7，VCC→3V3，GND→GND",
        ]
    )
    MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated final DIY MD -> {MD_PATH} ({MD_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_md()
    build_docx()
