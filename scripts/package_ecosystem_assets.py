"""Generate minimalist 512x512 PNG icons, add Apache-2.0 LICENSEs, and package official Agentic Hub ZIP bundles.

Produces official wrapped Agentic Hub packages conforming to openJiuwen-ai/skillhub:
- `home-assistant-iot-connector-1.0.0.zip`: wrapped `agent-mcp` (`<outer>/plugin.yaml`, `<outer>/icon.png`, `<outer>/home-assistant-iot-connector/...`)
- `confirm-then-escalate-skill-1.0.0.zip`: wrapped `skill` (`<outer>/plugin.yaml`, `<outer>/icon.png`, `<outer>/confirm-then-escalate-skill/...`)

Usage:
    uv run python scripts/package_ecosystem_assets.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import zipfile
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS_ROOT = REPO_ROOT / "ecosystem_assets"
DIST_DIR = ASSETS_ROOT / "dist"

APACHE_2_HEADER = """Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/

Copyright 2026 Team BaiShiKeAn (BaiJiaAn)

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""


def make_icon(dst: pathlib.Path, bg_top: tuple[int, int, int], bg_bot: tuple[int, int, int], symbol: str, subtitle: str) -> None:
    size = 512
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size))
    gdraw = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / (size - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        gdraw.line([(0, y), (size, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([16, 16, size - 16, size - 16], radius=108, fill=255)
    im.paste(grad, (0, 0), mask)
    draw = ImageDraw.Draw(im)

    draw.rounded_rectangle([24, 24, size - 24, size - 24], radius=100, outline=(255, 255, 255, 70), width=4)

    font_big = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 128)
    font_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 42)
    bb1 = draw.textbbox((0, 0), symbol, font=font_big)
    w1 = bb1[2] - bb1[0]
    draw.text(((size - w1) / 2 - bb1[0], 145 - bb1[1]), symbol, font=font_big, fill=(255, 255, 255, 255))

    bb2 = draw.textbbox((0, 0), subtitle, font=font_sub)
    w2 = bb2[2] - bb2[0]
    draw.text(((size - w2) / 2 - bb2[0], 335 - bb2[1]), subtitle, font=font_sub, fill=(230, 240, 255, 240))

    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, format="PNG", optimize=True)


def _render_plugin_yaml(
    *,
    name: str,
    version: str,
    display_name: str,
    description: str,
    runtime_type: str,
    author: str,
    tags: list[str],
) -> str:
    tag_lines = "\n".join(f"    - {t}" for t in tags)
    desc_json = json.dumps(description, ensure_ascii=False)
    disp_json = json.dumps(display_name, ensure_ascii=False)
    author_json = json.dumps(author, ensure_ascii=False)
    return (
        f"name: {name}\n"
        f'version: "{version}"\n'
        f"display_name: {disp_json}\n"
        f"description: {desc_json}\n"
        f"runtime:\n"
        f"  type: {runtime_type}\n"
        f"metadata:\n"
        f"  author: {author_json}\n"
        f"  tags:\n"
        f"{tag_lines}\n"
    )


def package_wrapped_asset(
    asset_dir: pathlib.Path,
    *,
    runtime_type: str,
    version: str,
    display_name: str,
    description: str,
    tags: list[str],
    author: str = "Team BaiShiKeAn (BaiJiaAn)",
    exclude_dirs: set[str] | None = None,
    exclude_files: set[str] | None = None,
    include_inner_root_icon: bool = False,
) -> pathlib.Path:
    name = asset_dir.name
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    outer = f"{name}-{version}"
    zip_path = DIST_DIR / f"{outer}.zip"
    skip_dirs = exclude_dirs or set()
    skip_files = exclude_files or set()

    plugin_yaml = _render_plugin_yaml(
        name=name,
        version=version,
        display_name=display_name,
        description=description,
        runtime_type=runtime_type,
        author=author,
        tags=tags,
    )

    icon_src = asset_dir / "assets" / "icon.png"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{outer}/plugin.yaml", plugin_yaml.encode("utf-8"))
        if icon_src.is_file():
            zf.write(icon_src, arcname=f"{outer}/icon.png")
            if include_inner_root_icon:
                zf.write(icon_src, arcname=f"{outer}/{name}/icon.png")
        for p in sorted(asset_dir.rglob("*")):
            if not p.is_file():
                continue
            rel_parts = p.relative_to(asset_dir).parts
            if "__pycache__" in rel_parts or p.suffix in {".pyc", ".pyo"}:
                continue
            if any(part in skip_dirs for part in rel_parts[:-1]):
                continue
            if p.name in skip_files:
                continue
            rel = p.relative_to(asset_dir).as_posix()
            zf.write(p, arcname=f"{outer}/{name}/{rel}")

    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    (DIST_DIR / f"{outer}.zip.sha256").write_text(f"{sha}  {zip_path.name}\n", encoding="utf-8")
    with zipfile.ZipFile(zip_path, "r") as zf:
        count = len(zf.namelist())
    print(f"Packaged {zip_path.name} ({zip_path.stat().st_size} bytes, {count} files, sha256={sha[:12]}...)")
    return zip_path


def main() -> None:
    specs = [
        (
            "confirm-then-escalate-skill",
            "skill",
            "1.0.0",
            "先确认后分级升级守护 Skill",
            "基于 openJiuwen Workflow 的“先温和确认本人、再分级超时升级”跨行业通用守护技能（支持遇险词直跳最高级、平安回复自动沉淀基线反馈，杜绝误报打扰）。",
            ["workflow", "escalation", "human-in-the-loop", "safety"],
            (47, 84, 235),
            (109, 74, 255),
            "L1→L4",
            "ESCALATE SKILL",
            set(),
            set(),
            False,
        ),
        (
            "home-assistant-iot-connector",
            "agent-mcp",
            "1.0.1",
            "Home Assistant IoT Connector",
            "面向 openJiuwen 的免安装远程物联网 MCP 连接器（Streamable HTTP remote-mcp，一键即用），内置高危事件 <5ms 0 Token 绕过大模型直达、日常传感规则快路径与设备离线/冻结活性自检。",
            ["connector", "iot", "home-assistant", "esp32", "remote-mcp"],
            (14, 154, 106),
            (37, 99, 235),
            "IoT",
            "HA CONNECTOR",
            # Exclude local Python source scripts/tests so the marketplace zip is pure zero-dependency remote-mcp
            {"scripts", "tests", "assets"},
            {"token-schema.json"},
            True,
        ),
    ]
    for name, rt, ver, disp, desc, tags, c1, c2, sym, sub, ex_dirs, ex_files, inner_icon in specs:
        adir = ASSETS_ROOT / name
        (adir / "LICENSE").write_text(APACHE_2_HEADER, encoding="utf-8")
        make_icon(adir / "assets" / "icon.png", c1, c2, sym, sub)
        package_wrapped_asset(
            adir,
            runtime_type=rt,
            version=ver,
            display_name=disp,
            description=desc,
            tags=tags,
            exclude_dirs=ex_dirs,
            exclude_files=ex_files,
            include_inner_root_icon=inner_icon,
        )


if __name__ == "__main__":
    main()
