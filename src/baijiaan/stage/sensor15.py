"""RC15 local C3 adapter. Importing it does not enumerate, open or write any port."""
from __future__ import annotations

import re
from pathlib import Path
from threading import Event
from typing import Callable


_BOOT = {"[百家安] C3 启动", "[百家安] RC7 三路 C3 启动"}
_DOORS = {"[采集] 门开": "open", "[采集] 门关": "closed"}
_ALARMS = {"[采集] SOS": "sos", "[采集] CO模拟": "co_test"}
_RADAR = re.compile(r"\[采集\] 雷达([有无])人 运动 ([0-9]{1,3}) 静止 ([0-9]{1,3}) 帧 (0|[1-9][0-9]{0,9})")
_MAX_FRAME = 0xFFFFFFFF
_MAX_BYTES = 192


class Sensor15:
    """One serial stream. Call feed and tick on the same thread with monotonic seconds.

    The C3 reports every 15 s or sooner on change. Allow another 5 s for USB
    jitter. Both door transitions and the post-close frame must be recent.
    Arrival only confirms an observed sequence, never the identity of a person.
    """

    STALE = 20.0
    DOOR_WINDOW = 20.0

    def __init__(self):
        self._last: float | None = None
        self._seq: int | None = None
        self._faulted = False
        self._quality = None
        self._opened: float | None = None
        self._closed: float | None = None

    def _fault(self) -> list[dict]:
        self._opened = self._closed = None
        if self._faulted:
            return []
        self._faulted = True
        return [{"kind": "fault"}]

    def tick(self, now: float) -> list[dict]:
        if self._last is None:
            self._last = now
        if now - self._last > self.STALE:
            return self._fault()
        if self._opened is not None and now - self._opened > self.DOOR_WINDOW:
            self._opened = None
        if self._closed is not None and now - self._closed > self.DOOR_WINDOW:
            self._closed = None
        return []

    def feed(self, line: str, now: float) -> list[dict]:
        line = line.rstrip("\r\n")
        quality,self._quality=self._quality,None
        marker=re.fullmatch(r"\[静候\] 帧 ([0-9]{1,10}) 秒 ([0-9]{1,6})",line)
        if marker:
            self._quality=tuple(map(int,marker.groups()))
            return self.tick(now)
        if line in _ALARMS:
            # Preserve direct SOS delivery even if the radar is offline.
            return [{"kind": _ALARMS[line]}] + self.tick(now)
        events = self.tick(now)
        if line in _BOOT:
            if self._seq is None:
                return events  # An initial boot gets one normal warmup window.
            self._seq = None
            self._last = now
            return events + self._fault()
        if line in _DOORS:
            if _DOORS[line] == "open":
                self._closed = None
                if self._opened is None and self._seq is not None and not self._faulted:
                    self._opened = now
            elif self._opened is not None:
                self._closed, self._opened = now, None
            return events + [{"kind": _DOORS[line]}]
        if not line.startswith("[采集] 雷达"):
            return events
        match = _RADAR.fullmatch(line)
        if not match:  # Includes the firmware's explicit 雷达断流.
            return events + self._fault()
        motion, still, seq = map(int, match.group(2, 3, 4))
        if max(motion, still) > 100 or seq > _MAX_FRAME:
            return events + self._fault()
        if seq == self._seq:
            return events  # Repeated frames do not extend the heartbeat.
        # C3 counts every decoded frame and may skip sequence numbers between reports.
        wrap = self._seq is not None and self._seq >= _MAX_FRAME - 65535 and seq < 65536
        if seq == 0 and not wrap:
            return events + self._fault()
        if self._seq is not None and seq < self._seq and not wrap:
            self._seq = seq
            return events + self._fault()
        self._seq, self._last = seq, now
        if self._faulted:
            self._faulted = False
            events.append({"kind": "recovered"})
        present = match[1] == "有"
        events.append({"kind": "presence", "present": present, "energy": max(motion, still),
                       "frame_seq": seq, "moving_energy": motion, "static_energy": still})
        if quality and quality[0]==seq and present:
            events[-1]['quiet_s']=quality[1]
        if present and self._closed is not None:
            self._closed = None
            events.append({"kind": "arrival"})
        return events


def _serial():
    import serial
    return serial


def read_port(port: str, on_line: Callable[[str], None], on_tick: Callable[[], None], stop: Event) -> None:
    """Block on one explicitly selected Windows COM port, never writing commands.

    The caller owns reconnection and must treat exceptions as a device fault.
    A fresh Sensor15 is needed for each new connection.
    """
    if not isinstance(port, str) or not re.fullmatch(r"COM[1-9][0-9]{0,3}", port, re.I | re.ASCII):
        raise ValueError("请明确指定 C3 串口，如 COM5。")
    if stop.is_set():
        return
    wire = _serial().Serial(port=None, baudrate=115200, timeout=0.25)
    wire.port = port.upper()
    wire.dtr = wire.rts = False
    pending = bytearray()
    discard = False
    try:
        wire.open()
        wire.reset_input_buffer()
        on_tick()
        while not stop.is_set():
            chunk = wire.read_until(b"\n", _MAX_BYTES)
            if stop.is_set():
                break
            if len(pending) + len(chunk) > _MAX_BYTES:
                discard = True
            if not discard:
                pending.extend(chunk)
            if chunk.endswith(b"\n"):
                if not discard:
                    try:
                        line = pending.decode("utf-8").rstrip("\r\n")
                    except UnicodeDecodeError:
                        line = ""
                    if line in _BOOT or line in _DOORS or line in _ALARMS or line.startswith(("[采集] 雷达","[静候] 帧 ")):
                        on_line(line)
                pending.clear()
                discard = False
            on_tick()
    finally:
        wire.close()
