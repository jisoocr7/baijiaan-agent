"""Build the shareable hardware kit from an explicit, credential-free file list."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import re

ROOT = Path(__file__).resolve().parents[1]
C3 = "hardware/esp32_c3_sensor_hub/"
S3 = "hardware/xiaozhi_s3/"
FILES = {
    "hardware/联调必读.md": "先读我.md",
    C3+"README.md": C3+"README.md",
    C3+"macOS.md": C3+"macOS.md",
    C3+"baijiaan_esp32_c3.ino": C3+"baijiaan_esp32_c3/baijiaan_esp32_c3.ino",
    C3+"sensor_logic.h": C3+"baijiaan_esp32_c3/sensor_logic.h",
    S3+"README.md": S3+"README.md",
    S3+"bridge.mjs": S3+"bridge.mjs",
    S3+"demo.mjs": S3+"demo.mjs",
    "frontend/baijiaanApi.js": "frontend/baijiaanApi.js",
}


def build():
    contents = {}
    for src, dest in FILES.items():
        text = (ROOT/src).read_text(encoding="utf-8")
        if src.endswith(".ino"):
            for name, expected in [("WIFI_SSID", "你的WiFi名称"), ("WIFI_PASS", "你的WiFi密码"),
                                   ("DEMO_KEY", ""), ("API_TOKEN", ""), ("ROOT_CA", "")]:
                if text.count(f'static const char {name}[] = "{expected}";') != 1:
                    raise ValueError(f"Restore the unconfigured template for {name}")
        if src == "hardware/联调必读.md":
            text = text.replace("](esp32_c3_sensor_hub/", "](hardware/esp32_c3_sensor_hub/").replace(
                "](xiaozhi_s3/", "](hardware/xiaozhi_s3/")
        contents[dest] = text.encode("utf-8")
    for name, data in contents.items():
        if name.endswith(".md"):
            for ref in re.findall(r"\]\(([^)]+)\)", data.decode()):
                if "://" not in ref and (Path(name).parent/ref).as_posix() not in contents:
                    raise ValueError(ref)
    output = ROOT/"hardware/kits/baijiaan-hardware.zip"
    output.parent.mkdir(exist_ok=True)
    temp = output.with_suffix(".tmp")
    with ZipFile(temp, "w") as archive:
        for name, data in contents.items():
            info = ZipInfo(name, date_time=(2026,12,20,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(temp) as archive:
        if archive.testzip() or any(archive.read(k) != v for k,v in contents.items()):
            raise ValueError("Archive verification failed")
    temp.replace(output)
    print(output.name, len(contents), "verified")


if __name__ == "__main__":
    build()
