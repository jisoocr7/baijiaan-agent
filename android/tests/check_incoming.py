"""Check isolated Android call traces without reading messages or initiating calls."""
from pathlib import Path
import argparse
import re


def check(trace: str) -> int:
    """Each sleeping call must present its own screen before ringing stops."""
    count = 0
    phase = None
    for line in trace.splitlines():
        match = re.search(r"\bBJAUsb\s*:\s*(.*)$", line)
        if not match:
            continue
        event = match.group(1).strip()
        if event in ("call-fullscreen-request asleep", "call-card-only asleep"):
            if phase:
                raise ValueError("overlapping call or missing stop")
            if "card-only" in event:
                raise ValueError("call card only, check full-screen access and channel")
            phase = "requested"
        elif event == "posted-13 asleep" and phase == "requested":
            phase = "posted"
        elif event == "incoming-created" and phase == "posted":
            phase = "created"
        elif event == "incoming-visible" and phase == "created":
            phase = "visible"
        elif event.startswith("call-stop ") and phase:
            if phase != "visible":
                raise ValueError(f"call stopped at {phase}, no foreground incoming page")
            count += 1
            phase = None
    if phase or not count:
        raise ValueError("missing complete screen-off call sample")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="UTF-8 logcat -d -s BJAUsb:I")
    args = parser.parse_args()
    try:
        calls = check(args.trace.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        parser.exit(1, f"FAIL: {error}\n")
    print(f"PASS: {calls} screen-off call(s) reached the incoming activity and stopped")
