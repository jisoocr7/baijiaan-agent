"""Build a separate, deliberately unpaired copy. No network, serial or flash access."""
from pathlib import Path
import argparse
import hashlib
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SR_SHA256 = "215cebbab0d4017952f8ab1e75a50a961dc7206c4ba6ec042b14597dd8c38a58"


def prepare(out, archive=None):
    if archive:
        with archive.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != SR_SHA256:
                raise ValueError("ESP-SR 2.6.2 archive checksum mismatch")
    out.mkdir(parents=True, exist_ok=False)
    for board in ("sensor18", "speaker18"):
        if board == "speaker18" and not archive:
            continue
        dest = out / board
        dest.mkdir()
        for file in (ROOT / board).iterdir():
            if file.name in {"pair.h", "credentials.h", "model.h"}:
                continue
            if file.suffix in {".c", ".h", ".ino"}:
                shutil.copyfile(file, dest / file.name)
        (dest / "pair.h").write_text(
            'static const uint8_t localAddress[6]={},other[6]={},pmk[16]={},lmk[16]={};\n'
            'static const char pass17[]="";\n', "ascii")
    (out / "sensor18/credentials.h").write_text(
        'static const char net18[]="",pwd18[]="",root18[]="",auth18[]="";\n', "ascii")
    if archive:
        shutil.copyfile(archive, out / "espressif__esp-sr-v2.6.2.zip")
        subprocess.run([sys.executable, str(ROOT / "pack_model.py")], cwd=out, check=True)
        (out / "model.h").rename(out / "speaker18/model.h")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--esp-sr", type=Path, help="Espressif ESP-SR 2.6.2 component archive")
    args = parser.parse_args()
    prepare(args.output.resolve(), args.esp_sr)
