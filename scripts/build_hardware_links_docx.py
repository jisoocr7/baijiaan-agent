"""Build a clean, clickable-hyperlink Word (.docx) & Markdown hardware shopping guide for 谢政茹.

Each hardware item shows BOTH DIY and Finished Product options side-by-side with exact model codes,
quantities, exact Taobao SKUs, shop names, verified prices, and real clickable OOXML hyperlinks.

Usage:
    uv run python scripts/build_hardware_links_docx.py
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
DOCX_PATH = OUT_DIR / "谢政茹_硬件精准采购清单与淘宝链接.docx"
MD_PATH = OUT_DIR / "谢政茹_硬件精准采购清单与淘宝链接.md"

COLOR_RED = RGBColor(0xB8, 0x20, 0x2A)
COLOR_GREEN = RGBColor(0x0A, 0x7A, 0x53)
COLOR_LINK = RGBColor(0x1D, 0x4E, 0xD8)
HEX_RED_BG = "FEECEF"
HEX_GREEN_BG = "E8F8F1"
HEX_AMBER_BG = "FFF7E6"
HEX_AMBER_BAR = "D97706"


ITEMS = [
    {
        "num": "①",
        "name": "智能插座（监测早起烧水功率基线）",
        "qty": "1 个",
        "summary_tag": "必须买成品（220V强电）",
        "is_must_buy": True,
        "options": [
            {
                "mode": "DIY 自制方案",
                "badge": "禁止自制",
                "badge_kind": "red",
                "model": "不提供 DIY 方案（安全红线）",
                "qty": "—",
                "shop": "—",
                "sku": "直连 220V 交流强电及 1500W 电水壶，严禁手焊继电器或互感器。",
                "price": "—",
                "links": [],
                "note": "强电安全第一，两套方案均统一购买下方成品插座。",
            },
            {
                "mode": "成品方案（必选）",
                "badge": "强电必买成品",
                "badge_kind": "red",
                "model": "小米米家智能插座 3（型号 ZNCZ301KK，Wi-Fi 带功率/电量统计）",
                "qty": "1 个",
                "shop": "米粉优选正品智能设备（淘宝 4.7分，现货免邮）",
                "sku": "小米智能插座3",
                "price": "¥56.9（免运费）",
                "links": [
                    ("主推荐现货链接", "https://item.taobao.com/item.htm?id=839356298933&skuId=5604709325146"),
                    ("备用链接（xiaomi智能家居生活馆，¥58.8 预售7天）", "https://item.taobao.com/item.htm?id=1041017069560"),
                ],
                "note": "小米官旗已下架插座 3（仅售插座 4）；主图明确标注 Wi-Fi 直连与电量统计，无需网关。",
            },
        ],
    },
    {
        "num": "②",
        "name": "老人端语音终端（开源小智 AI ESP32-S3）",
        "qty": "1 套",
        "summary_tag": "可 DIY / 可买免焊成品",
        "is_must_buy": False,
        "options": [
            {
                "mode": "DIY 自制方案",
                "badge": "散件自搭",
                "badge_kind": "green",
                "model": "开源小智 AI ESP32-S3-N16R8 散件套件（核心板+麦+功放+喇叭+屏幕+面包板）",
                "qty": "1 套",
                "shop": "源地工作室 VCC GND studio（淘宝17年老店 4.9分）",
                "sku": "0.91寸OLED-N16R8-散件（¥69）或 1.3寸LCD-N16R8-散件（¥85）；USB线选「默认不配」；电池板选「不需要」",
                "price": "¥69 或 ¥85（+运费 ¥6）",
                "links": [
                    ("小智散件 DIY 链接", "https://item.taobao.com/item.htm?id=879338751752&skuId=5763116369428"),
                ],
                "note": "拍散件前问客服排针是否已焊好；如手头没有电烙铁，建议直接选下方已装壳免焊成品！",
            },
            {
                "mode": "成品方案（推荐零焊）",
                "badge": "已装壳免焊",
                "badge_kind": "blue",
                "model": "开源小智 AI ESP32-S3-N16R8 成品外壳版（带屏+麦+喇叭+按键+外壳）",
                "qty": "1 套",
                "shop": "征辰科技（淘宝 4.7分，现货）",
                "sku": "颜色选「萌兔-wifi版本」（或「恐龙-wifi版本」），版本务必选「开源版」",
                "price": "¥99（+运费 ¥4）",
                "links": [
                    ("小智成品开源版链接", "https://item.taobao.com/item.htm?id=999751961694&skuId=5985001097924"),
                ],
                "note": "拍前顺便问客服一句：「开源版是否支持 USB-C 自行烧录 78/xiaozhi-esp32 自定义服务器固件？」",
            },
        ],
    },
    {
        "num": "③",
        "name": "门窗传感器 / 门磁（感知老人有没有出门）",
        "qty": "1 套 / 1 个",
        "summary_tag": "可 DIY（省网关）/ 可买成品",
        "is_must_buy": False,
        "options": [
            {
                "mode": "DIY 自制方案（推荐省钱）",
                "badge": "可自制·省网关",
                "badge_kind": "green",
                "model": "有线磁控干簧管门磁开关套件（14×23mm，两线引出）",
                "qty": "1 套",
                "shop": "深圳市优信电子科技有限公司（5金冠，与 ④⑤ 同店！）",
                "sku": "单一规格（直接拍即可）",
                "price": "¥6.23（免运费）",
                "links": [
                    ("优信电子·有线门磁链接", "https://item.taobao.com/item.htm?id=559253594242"),
                ],
                "note": "直接插下方 ESP32-C3 引脚走 Wi-Fi 上报，省去 ¥476.9 的小米多模网关！（缺点是门框旁需拉线）",
            },
            {
                "mode": "成品方案",
                "badge": "米家成品·需网关",
                "badge_kind": "blue",
                "model": "小米米家门窗传感器 2（蓝牙版，型号 MCCGQ02HL）",
                "qty": "1 个",
                "shop": "小米官方旗舰店（天猫 5.0分，与 ⑤ 成品同店）",
                "sku": "单一规格（直接拍即可）",
                "price": "¥49（+运费 ¥10）",
                "links": [
                    ("小米官旗·门窗传感器 2 链接", "https://detail.tmall.com/item.htm?id=643567987135"),
                ],
                "note": "纽扣电池贴门框免拉线、出镜最美观，但蓝牙版需搭配器件 ⑥ 多模网关才能接入 Home Assistant。",
            },
        ],
    },
    {
        "num": "④",
        "name": "毫米波存在感应 + ESP32 采集板（测有人 + 防假在线）",
        "qty": "雷达×1 + 板×1",
        "summary_tag": "免焊 DIY 组合（不含杜邦线）",
        "is_must_buy": False,
        "options": [
            {
                "mode": "4A. 毫米波雷达模块（两版共用）",
                "badge": "已焊排针免焊",
                "badge_kind": "green",
                "model": "海凌科 HLK-LD2410C 毫米波人体存在感应模块（5脚 2.54mm 已焊排针）",
                "qty": "1 个",
                "shop": "深圳市优信电子科技有限公司（与 4B、③⑤ DIY 同店！）",
                "sku": "LD2410C雷达感应模块（⚠️ 别选错旁边的 LD2410C-P）",
                "price": "¥18.69（免运费）",
                "links": [
                    ("优信电子·HLK-LD2410C 链接", "https://item.taobao.com/item.htm?id=704701002325&skuId=6132815089886"),
                ],
                "note": "排针已焊好，用你手头的母对母杜邦线直插即可；市面成品不开放原始能量值，此件统一买模块。",
            },
            {
                "mode": "4B. ESP32-C3 开发板（两版共用）",
                "badge": "已焊排针免焊",
                "badge_kind": "green",
                "model": "ESP32-C3 开发板（Type-C 口 + 5V/GND 引脚，一板三用接雷达/门磁/按键）",
                "qty": "1 块（可按需加 1 块备用）",
                "shop": "深圳市优信电子科技有限公司（同店）",
                "sku": "ESP32-C3开发板_经典版_焊接（¥17.64）或 简约版_焊接（¥13.23）——务必选带「_焊接」后缀！",
                "price": "¥17.64 / ¥13.23（免运费）",
                "links": [
                    ("优信电子·ESP32-C3 经典版_焊接链接", "https://item.taobao.com/item.htm?id=963968745443&skuId=5902293825602"),
                    ("简约版_焊接链接（¥13.23）", "https://item.taobao.com/item.htm?id=963968745443&skuId=5902293825600"),
                ],
                "note": "⚠️ 你这边已有杜邦线，这里不用再买杜邦线！买已焊排针版直接插线即可，全程零焊接。",
            },
        ],
    },
    {
        "num": "⑤",
        "name": "物理紧急报警测试开关（安全触发 CO/燃气演示）",
        "qty": "1 个",
        "summary_tag": "可 DIY 省网关 / 可买成品",
        "is_must_buy": False,
        "options": [
            {
                "mode": "DIY 自制方案（推荐省钱）",
                "badge": "可自制·省网关",
                "badge_kind": "green",
                "model": "大按键开关模块（带键帽轻触按键，3脚已焊排针免焊直连 MCU）",
                "qty": "1 个",
                "shop": "深圳市优信电子科技有限公司（与 ③④ 同店合单免邮！）",
                "sku": "红色 红色帽（或 黄色 黄色帽）",
                "price": "¥1.38（合单免邮）",
                "links": [
                    ("优信电子·大按键模块链接", "https://item.taobao.com/item.htm?id=564674095028"),
                ],
                "note": "插到上面 ESP32-C3 的 GPIO 上，按一下即可安全模拟 CO/燃气报警，严禁买真燃气测试。",
            },
            {
                "mode": "成品方案",
                "badge": "米家成品·需网关",
                "badge_kind": "blue",
                "model": "小米无线开关（蓝牙版 / 蓝牙 Mesh 单键，型号 XMWXKG01LM）",
                "qty": "1 个",
                "shop": "小米官方旗舰店（天猫 5.0分，与 ③ 成品同店）",
                "sku": "单一规格（直接拍即可）",
                "price": "¥39（免运费）",
                "links": [
                    ("小米官旗·无线开关蓝牙版链接", "https://detail.tmall.com/item.htm?id=649989507024"),
                ],
                "note": "白色圆形无线按钮放桌面最像商用套件，但需搭配下方器件 ⑥ 多模网关接入 Home Assistant。",
            },
        ],
    },
    {
        "num": "⑥",
        "name": "家庭中枢网关（仅当购买米家蓝牙件时需要）",
        "qty": "0 个或 1 个",
        "summary_tag": "DIY 方案直接省掉（¥0）",
        "is_must_buy": True,
        "options": [
            {
                "mode": "DIY 自制方案（省钱关键！）",
                "badge": "直接省掉 ¥0",
                "badge_kind": "green",
                "model": "不需要购买！",
                "qty": "0 个",
                "shop": "—",
                "sku": "若器件 ③门磁 和 ⑤开关 均选 DIY 方案（接 ESP32 走 Wi-Fi），家里无米家蓝牙设备，完全无需网关。",
                "price": "¥0（立省 ¥476.9）",
                "links": [],
                "note": "这就是最推荐 DIY 门磁+按键的原因——插座本身是 Wi-Fi 直连，不依赖网关！",
            },
            {
                "mode": "成品方案（⚠️ 溢价预警）",
                "badge": "官旗已下架·溢价高",
                "badge_kind": "red",
                "model": "小米智能多模网关 2（型号 ZNDMWG04LM）",
                "qty": "1 个",
                "shop": "小米宏东科技（淘宝 4.7分，第三方现货）",
                "sku": "小米智能多模网关2 现货速发",
                "price": "¥476.9（免运费）",
                "links": [
                    ("第三方现货·小米智能多模网关 2 链接", "https://item.taobao.com/item.htm?id=681437004444&skuId=5053392378280"),
                ],
                "note": "⚠️ 小米官方旗舰店已停售多模网关 2，低价旧链接全部缺货，目前第三方溢价极高，建议优先选 DIY 省掉此项。",
            },
        ],
    },
]


def add_hyperlink(paragraph, text: str, url: str, font_size: float = 8.4, bold: bool = False) -> None:
    """Insert a genuine clickable OOXML hyperlink into a python-docx paragraph."""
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


def add_cover(doc: Document) -> None:
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    cell = banner.cell(0, 0)
    cell.width = Cm(16.6)
    style.set_cell_shading(cell, style.HEX_PRIMARY)
    style.set_cell_margins(cell, top=155, bottom=155, left=200, right=190)
    style.prevent_row_split(banner.rows[0])

    pk = cell.paragraphs[0]
    pk.paragraph_format.space_before = Pt(0)
    pk.paragraph_format.space_after = Pt(3)
    rk = pk.add_run("百事可安队 · 百家安（BaiJiaAn）复赛硬件采购专享清单")
    style.set_run_font(rk, size=9.0, bold=True, color=RGBColor(0xD6, 0xE4, 0xFF))

    pt = cell.add_paragraph()
    pt.paragraph_format.space_before = Pt(0)
    pt.paragraph_format.space_after = Pt(4)
    rt = pt.add_run("硬件精准型号、数量与淘宝链接对照表（含 DIY / 成品双方案）")
    style.set_run_font(rt, size=15.5, bold=True, color=style.COLOR_WHITE)

    ps = cell.add_paragraph()
    ps.paragraph_format.space_before = Pt(0)
    ps.paragraph_format.space_after = Pt(0)
    rs = ps.add_run("发给谢政茹直接对照下单 · 全部链接已实测核对 · 文中蓝色链接均可 Ctrl+点击直达淘宝页面")
    style.set_run_font(rs, size=9.2, color=RGBColor(0xEE, 0xF3, 0xFF))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)

    # Compact recommendation callout
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    c = tbl.cell(0, 0)
    c.width = Cm(16.6)
    style.set_cell_shading(c, HEX_AMBER_BG)
    style.set_cell_margins(c, top=90, bottom=90, left=145, right=130)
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
        "**重要省钱发现**：刚才实查淘宝发现「小米智能多模网关 2」官旗已停售下架，第三方现货炒到 **¥476.9**！因此门磁和开关用 ESP32 DIY 可直接省掉网关。",
        "**杜邦线说明**：你这边已有杜邦线，以下全部方案均**不含杜邦线**，且所有散件均已挑好**已焊排针免焊版**，直接插杜邦线即可使用。",
        "**推荐组合速查**：★ **零焊接高性价比组合（约 ¥204，最推荐）** = ①成品插座 + ②成品小智开源版 + 优信电子 4 件免焊件（③门磁 + ④雷达 + ④ESP32-C3 + ⑤大按键），无需网关、全程零焊接！",
    ]
    for idx, line in enumerate(notes):
        p = c.paragraphs[0] if idx == 0 else c.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.5 if idx < len(notes) - 1 else 0)
        p.paragraph_format.line_spacing = 1.26
        style.add_inline_formatted(p, line, base_size=8.9, base_color=style.COLOR_INK)

    sp2 = doc.add_paragraph()
    sp2.paragraph_format.space_before = Pt(0)
    sp2.paragraph_format.space_after = Pt(3)


def add_section_h1(doc: Document, text: str) -> None:
    p = doc.add_heading("", level=1)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    style.set_run_font(r, size=12.5, bold=True, color=style.COLOR_PRIMARY)
    style.add_p_bottom_border(p, color_hex=style.HEX_H1_LINE, sz="10")


def add_item_table(doc: Document, item: dict) -> None:
    # Compact item sub-header
    p_hdr = doc.add_heading("", level=2)
    p_hdr.paragraph_format.space_before = Pt(7)
    p_hdr.paragraph_format.space_after = Pt(3)
    p_hdr.paragraph_format.keep_with_next = True

    r_num = p_hdr.add_run(f"器件 {item['num']}  {item['name']}  ")
    style.set_run_font(r_num, size=10.6, bold=True, color=style.COLOR_INK)
    r_qty = p_hdr.add_run(f"｜ 数量：{item['qty']} ｜ {item['summary_tag']}")
    style.set_run_font(
        r_qty,
        size=9.0,
        bold=True,
        color=COLOR_RED if item["is_must_buy"] else COLOR_GREEN,
    )

    tbl = doc.add_table(rows=1 + len(item["options"]), cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    style.set_table_borders(tbl)
    col_widths = [2.6, 5.2, 2.35, 6.45]

    headers = ["方案类型", "精准型号与规格（SKU）", "数量 / 参考价", "店铺与可点击淘宝链接"]
    hdr_row = tbl.rows[0]
    style.repeat_header_row(hdr_row)
    style.prevent_row_split(hdr_row)
    for ci, htxt in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Cm(col_widths[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        style.set_cell_shading(cell, style.HEX_PRIMARY)
        style.set_cell_margins(cell, top=65, bottom=65, left=75, right=75)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        if ci == 2:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(htxt)
        style.set_run_font(r, size=8.6, bold=True, color=style.COLOR_WHITE)

    for ri, opt in enumerate(item["options"]):
        row = tbl.rows[ri + 1]
        style.prevent_row_split(row)
        keep_row_with_next = ri < len(item["options"]) - 1
        bg = "FFFFFF" if ri % 2 == 0 else style.HEX_ZEBRA

        # Col 0: Mode + colored badge
        c0 = row.cells[0]
        c0.width = Cm(col_widths[0])
        c0.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        if opt["badge_kind"] == "red":
            style.set_cell_shading(c0, HEX_RED_BG)
            b_color = COLOR_RED
        elif opt["badge_kind"] == "green":
            style.set_cell_shading(c0, HEX_GREEN_BG)
            b_color = COLOR_GREEN
        else:
            style.set_cell_shading(c0, style.HEX_CALLOUT_BG)
            b_color = style.COLOR_PRIMARY
        style.set_cell_margins(c0, top=65, bottom=65, left=75, right=75)
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_before = Pt(0)
        p0.paragraph_format.space_after = Pt(2)
        p0.paragraph_format.line_spacing = 1.2
        r0 = p0.add_run(opt["mode"])
        style.set_run_font(r0, size=8.6, bold=True, color=style.COLOR_INK)
        p0b = c0.add_paragraph()
        p0b.paragraph_format.space_before = Pt(0)
        p0b.paragraph_format.space_after = Pt(0)
        r0b = p0b.add_run(f"[{opt['badge']}]")
        style.set_run_font(r0b, size=8.0, bold=True, color=b_color)

        # Col 1: Model + SKU + Note
        c1 = row.cells[1]
        c1.width = Cm(col_widths[1])
        c1.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        style.set_cell_shading(c1, bg)
        style.set_cell_margins(c1, top=65, bottom=65, left=75, right=75)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(2)
        p1.paragraph_format.line_spacing = 1.22
        r1 = p1.add_run(opt["model"])
        style.set_run_font(r1, size=8.6, bold=True, color=style.COLOR_INK)

        p1s = c1.add_paragraph()
        p1s.paragraph_format.space_before = Pt(0)
        p1s.paragraph_format.space_after = Pt(2)
        p1s.paragraph_format.line_spacing = 1.2
        sku_label = "选 SKU：" if opt["links"] else "说明："
        r1sl = p1s.add_run(sku_label)
        style.set_run_font(r1sl, size=8.2, bold=True, color=style.COLOR_PRIMARY)
        r1sv = p1s.add_run(opt["sku"])
        style.set_run_font(r1sv, size=8.2, color=style.COLOR_BODY)

        if opt["note"]:
            p1n = c1.add_paragraph()
            p1n.paragraph_format.space_before = Pt(0)
            p1n.paragraph_format.space_after = Pt(0)
            p1n.paragraph_format.line_spacing = 1.18
            r1n = p1n.add_run(f"提示：{opt['note'].replace('⚠️', '⚠')}")
            style.set_run_font(r1n, size=7.9, color=COLOR_RED if "⚠" in opt["note"] else style.COLOR_MUTED)

        # Col 2: Qty + Price
        c2 = row.cells[2]
        c2.width = Cm(col_widths[2])
        c2.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        style.set_cell_shading(c2, bg)
        style.set_cell_margins(c2, top=65, bottom=65, left=55, right=55)
        p2 = c2.paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(3)
        r2q = p2.add_run(opt["qty"])
        style.set_run_font(r2q, size=8.6, bold=True, color=style.COLOR_INK)
        p2p = c2.add_paragraph()
        p2p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2p.paragraph_format.space_before = Pt(0)
        p2p.paragraph_format.space_after = Pt(0)
        p2p.paragraph_format.line_spacing = 1.18
        price_color = COLOR_GREEN if opt["price"].startswith("¥0") else (COLOR_RED if "¥476" in opt["price"] else style.COLOR_PRIMARY)
        r2p = p2p.add_run(opt["price"])
        style.set_run_font(
            r2p,
            size=8.4,
            bold=True,
            color=price_color,
        )

        # Col 3: Shop + Clickable Hyperlinks + Raw URL text for copy
        c3 = row.cells[3]
        c3.width = Cm(col_widths[3])
        c3.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        style.set_cell_shading(c3, bg)
        style.set_cell_margins(c3, top=65, bottom=65, left=75, right=75)
        p3 = c3.paragraphs[0]
        p3.paragraph_format.space_before = Pt(0)
        p3.paragraph_format.space_after = Pt(2.5)
        p3.paragraph_format.line_spacing = 1.2
        r3s_lbl = p3.add_run("店铺：")
        style.set_run_font(r3s_lbl, size=8.2, bold=True, color=style.COLOR_INK)
        r3s_val = p3.add_run(opt["shop"])
        style.set_run_font(r3s_val, size=8.2, color=style.COLOR_BODY)

        if not opt["links"]:
            p_nl = c3.add_paragraph()
            p_nl.paragraph_format.space_before = Pt(0)
            p_nl.paragraph_format.space_after = Pt(0)
            r_nl = p_nl.add_run("无需下单购买")
            style.set_run_font(r_nl, size=8.2, color=style.COLOR_MUTED)
        else:
            for l_idx, (label, url) in enumerate(opt["links"]):
                pl = c3.add_paragraph()
                pl.paragraph_format.space_before = Pt(0)
                pl.paragraph_format.space_after = Pt(2 if l_idx < len(opt["links"]) - 1 else 0)
                pl.paragraph_format.line_spacing = 1.18
                rl_lbl = pl.add_run(f"▸ {label}：")
                style.set_run_font(rl_lbl, size=8.0, bold=True, color=style.COLOR_INK)
                pl.add_run().add_break()
                add_hyperlink(pl, url, url, font_size=7.7)

        if keep_row_with_next:
            for cell_k in row.cells:
                for p_k in cell_k.paragraphs:
                    p_k.paragraph_format.keep_with_next = True

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def build_docx() -> None:
    doc = Document()
    doc.core_properties.title = "百家安 · 谢政茹硬件精准采购清单与淘宝链接"
    doc.core_properties.author = "百事可安队 · 韦昊"
    doc.core_properties.subject = "逐件对照 DIY 与成品淘宝链接、精确型号与数量"

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.75)
    sec.bottom_margin = Cm(1.7)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr_p.add_run("百家安（BaiJiaAn）硬件精准采购清单（DIY / 成品双方案淘宝链接）  ｜  谢政茹专属")
    style.set_run_font(rh, size=8.0, color=style.COLOR_MUTED)
    style.add_p_bottom_border(hdr_p, color_hex=style.HEX_BORDER, sz="4")

    for ftr in (sec.footer.paragraphs[0], sec.first_page_footer.paragraphs[0]):
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        style.add_page_number_field(ftr)

    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = style.COLOR_BODY
    normal._element.get_or_add_rPr().append(
        parse_xml(
            f'<w:rFonts {nsdecls("w")} w:ascii="Microsoft YaHei" '
            'w:hAnsi="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/>'
        )
    )

    add_cover(doc)

    # Section 1: Quick combo comparison table
    add_section_h1(doc, "一、三种采购组合总价速查（先拍板走哪一档，再对照下方链接加购）")
    combo_headers = ["采购组合", "怎么搭配（均不含杜邦线）", "预计总价", "特点与推荐度"]
    combo_rows = [
        [
            "**组合 A（零焊接最推荐）**",
            "① 成品插座 + ② **成品小智开源版** + 优信电子 4 件（③DIY门磁 + ④雷达 + ④ESP32-C3 + ⑤DIY按键）；**不买 ⑥ 网关**",
            "**约 ¥204**",
            "★ **最推荐！** 全程免电烙铁、零焊接，直插你的杜邦线，省掉 ¥476.9 溢价网关。",
        ],
        [
            "**组合 B（全 DIY 极客省钱）**",
            "① 成品插座 + ② **小智散件 DIY 套件** + 优信电子 4 件（③DIY门磁 + ④雷达 + ④ESP32-C3 + ⑤DIY按键）；**不买 ⑥ 网关**",
            "**约 ¥176**",
            "成本最低、极客感最满；拍前问清小智散件排针是否免焊（需要手头有电烙铁或确认免焊）。",
        ],
        [
            "**组合 C（全米家成品版）**",
            "① 成品插座 + ② 成品小智开源版 + ③ 米家门磁 + ⑤ 米家无线开关 + **⑥ 第三方多模网关 2** + 优信电子 2 件（④雷达 + ④ESP32-C3）",
            "**约 ¥771**",
            "外观全无线最美观，但因多模网关 2 官旗停售第三方炒至 ¥476.9，溢价偏高。",
        ],
    ]
    style.add_styled_table(doc, combo_headers, combo_rows)

    # Section 2: Per-item DIY vs Finished dual tables
    add_section_h1(doc, "二、6 大硬件逐件对照清单（每件均附 DIY 与成品精准淘宝链接）")
    for item in ITEMS:
        add_item_table(doc, item)

    # Section 3: Shop grouping & free-reuse reminder
    add_section_h1(doc, "三、同店合单省运费清单 & 家里现成复用（¥0）")
    shop_headers = ["同一店铺打包加购", "可一次加购的器件（按组合挑选）", "省心提示"]
    shop_rows = [
        [
            "**深圳市优信电子科技有限公司**（5金冠）",
            "④A 毫米波模块（LD2410C）+ ④B ESP32-C3（选 `_焊接`）+ ③ 有线门磁 + ⑤ 红色大按键模块",
            "4 件全部同店一次性加购，**免运费且全部已焊排针免焊**，直接插你手头的杜邦线！",
        ],
        [
            "**小米官方旗舰店**（仅选组合 C 需拍）",
            "③ 米家门窗传感器 2（MCCGQ02HL）+ ⑤ 小米无线开关蓝牙版（XMWXKG01LM）",
            "两件同店加购；如果走推荐的组合 A/B，这两件和 ⑥ 网关都不用买。",
        ],
        [
            "**家里/宿舍现成复用（¥0）**",
            "• 你的母对母杜邦线（不用买）<br>• 笔记本电脑/客厅电视（模拟电视端弹窗）<br>• 手头旧手机 + 日常手机（收飞书实时提醒卡片）",
            "所有演示手机与设备均为本地复用，无需额外采购。",
        ],
    ]
    style.add_styled_table(doc, shop_headers, shop_rows)

    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)
    print(f"Generated clickable hardware guide DOCX -> {DOCX_PATH} ({DOCX_PATH.stat().st_size} bytes)")


def build_md() -> None:
    lines: list[str] = [
        "# 百家安（BaiJiaAn）硬件精准采购清单与淘宝链接（谢政茹专属）",
        "",
        "> **省钱大发现**：实测淘宝发现「小米智能多模网关 2」官旗已停售下架，第三方现货炒至 **¥476.9**；采用 ESP32 DIY 门磁与按键可直接省掉网关！",
        "> **杜邦线说明**：你这边已有杜邦线，全表均已去掉不用买；所有散件均已挑好**已焊排针免焊版**。",
        "> **最推荐组合（零焊接省钱版，约 ¥204）**：① 成品插座 + ② 成品小智开源版 + 优信电子 4 件免焊件（③门磁 + ④雷达 + ④ESP32-C3 + ⑤大按键），无需网关。",
        "",
        "---",
        "",
        "## 一、三种组合总价速查",
        "",
        "| 采购组合 | 搭配方式（均不含杜邦线） | 预计总价 | 推荐度 |",
        "|---|---|---:|---|",
        "| **组合 A（零焊接最推荐）** | ①成品插座 + ②成品小智开源版 + 优信电子 4 件（③DIY门磁+④雷达+④ESP32-C3+⑤DIY按键），不买网关 | **约 ¥204** | ★ 最推荐，全程免焊接省 ¥476 |",
        "| **组合 B（全 DIY 省钱）** | ①成品插座 + ②小智散件 DIY 套件 + 优信电子 4 件，不买网关 | **约 ¥176** | 成本最低（拍前问小智散件排针是否免焊） |",
        "| **组合 C（全米家成品）** | ①成品插座 + ②成品小智 + ③米家门磁 + ⑤米家无线开关 + ⑥第三方多模网关 2 + 优信电子 2 件 | **约 ¥771** | 网关官旗停售第三方溢价高 |",
        "",
        "---",
        "",
        "## 二、6 大硬件逐件对照（每件均附 DIY 与成品淘宝链接）",
        "",
    ]
    for item in ITEMS:
        lines.append(f"### 器件 {item['num']} {item['name']}（数量：{item['qty']}｜{item['summary_tag']}）")
        lines.append("")
        for opt in item["options"]:
            lines.append(f"- **{opt['mode']}（{opt['badge']}）**")
            lines.append(f"  - 型号：{opt['model']}")
            lines.append(f"  - 数量：{opt['qty']}｜参考价：{opt['price']}")
            lines.append(f"  - 店铺：{opt['shop']}")
            lines.append(f"  - 选 SKU：{opt['sku']}")
            for lbl, url in opt["links"]:
                lines.append(f"  - {lbl}：{url}")
            if opt["note"]:
                lines.append(f"  - 提示：{opt['note']}")
        lines.append("")

    MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    MD_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated matching Markdown -> {MD_PATH} ({MD_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_md()
    build_docx()
