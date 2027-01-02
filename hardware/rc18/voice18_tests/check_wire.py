"""Check actual desktop and firmware codecs with in-memory fake peripherals."""
import argparse
import io
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import voice18_bridge as bridge


def check(executable: Path):
    with tempfile.TemporaryDirectory() as output:
        source = Path(output) / "source"
        result = Path(output) / "frames"
        source.write_bytes(bridge.encode(struct.pack("<h", -81) * 1024))
        subprocess.run(
            [executable.resolve(), source, result],
            check=True,
            timeout=8,
        )
        data = io.BytesIO(result.read_bytes())
        for _ in range(2):
            if bridge.read_audio(data) != struct.pack("<h", 23) * 1024:
                raise ValueError("PCM mismatch")
        if bridge.read_audio(data) is not None or data.read():
            raise ValueError("Invalid end of stream")
    print("PASS: desktop to board 1024 samples, board to desktop 2048 samples and END")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    check(parser.parse_args().executable)
