"""Generate minimalist 512x512 PNG icons, add Apache-2.0 LICENSEs, and package Agentic Hub ZIP bundles.

Usage:
    uv run python scripts/package_ecosystem_assets.py
"""
from __future__ import annotations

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
    draw = ImageDraw.Draw(im)

    # Smooth vertical gradient inside rounded app-icon squircle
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

    # Subtle inner hairline border
    draw.rounded_rectangle([24, 24, size - 24, size - 24], radius=100, outline=(255, 255, 255, 70), width=4)

    # Minimal geometric emblem + clean label
    font_big = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 128)
    font_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 42)
    bb1 = draw.textbbox((0, 0), symbol, font=font_big)
    w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    draw.text(((size - w1) / 2 - bb1[0], 145 - bb1[1]), symbol, font=font_big, fill=(255, 255, 255, 255))

    bb2 = draw.textbbox((0, 0), subtitle, font=font_sub)
    w2 = bb2[2] - bb2[0]
    draw.text(((size - w2) / 2 - bb2[0], 335 - bb2[1]), subtitle, font=font_sub, fill=(230, 240, 255, 240))

    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, format="PNG", optimize=True)


def package_asset(asset_dir: pathlib.Path, version: str = "1.0.0") -> pathlib.Path:
    assert (asset_dir / "SKILL.md").exists(), f"SKILL.md missing at root of {asset_dir}"
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = DIST_DIR / f"{asset_dir.name}-{version}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(asset_dir.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                arc = str(p.relative_to(asset_dir)).replace("\\", "/")
                zf.write(p, arcname=arc)
    # Verify SKILL.md is strictly at zip root
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert "SKILL.md" in names, f"SKILL.md not at zip root! Got: {names}"
    print(f"Packaged {zip_path.name} ({zip_path.stat().st_size} bytes, {len(names)} files, root SKILL.md verified)")
    return zip_path


def main() -> None:
    specs = [
        ("confirm-then-escalate-skill", (47, 84, 235), (109, 74, 255), "L1→L4", "ESCALATE SKILL"),
        ("home-assistant-iot-connector", (14, 154, 106), (37, 99, 235), "IoT", "HA CONNECTOR"),
    ]
    for name, c1, c2, sym, sub in specs:
        adir = ASSETS_ROOT / name
        (adir / "LICENSE").write_text(APACHE_2_HEADER, encoding="utf-8")
        make_icon(adir / "assets" / "icon.png", c1, c2, sym, sub)
        package_asset(adir, "1.0.0")


if __name__ == "__main__":
    main()
