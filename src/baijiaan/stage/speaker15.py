"""Opt-in XiaoZhi S3 check-in. Importing this module never opens hardware."""
from __future__ import annotations

import asyncio
import contextlib
import os
from pathlib import Path
import re
import subprocess
import sys

_TOOL = Path(__file__).resolve().parent
_RESULTS = {b"safe": "safe", b"help": "help", b"unclear": "unclear", b"silent": "silent"}


def _port(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"COM[1-9][0-9]{0,3}", value, re.I | re.ASCII):
        raise ValueError("请明确指定小智 S3 的 COM 端口。")
    return value.upper()


def ask_once(port: str) -> str:
    """Block for one acknowledged exchange. Device or recognition faults raise."""
    selected = _port(port)
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--once", selected],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("小智问安超时，请检查设备连接。") from None
    except OSError:
        raise RuntimeError("无法启动本机小智问安工具。") from None
    if result.returncode != 0 or result.stdout not in _RESULTS:
        raise RuntimeError("小智问安未完成，请检查端口、设备和本机识别组件。")
    return _RESULTS[result.stdout]


class _SilentAcknowledged(Exception):
    """Stop before the standalone tool's simulated phone and family steps."""


class Standby:
    """Load the local recognizer before a request. Open USB only on prepare()."""
    def __init__(self,port):
        self.port=_port(port)
        self.process=None

    async def warm(self):
        self.process=await asyncio.create_subprocess_exec(
            sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--live", self.port,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        await self.expect('model',60)

    async def expect(self,stage,seconds):
        line=await asyncio.wait_for(self.process.stdout.readline(),seconds)
        self.check_error(line)
        if line!=(stage+'\n').encode():
            raise RuntimeError('设备未完成 '+stage)

    def check_error(self,line):
        if line.startswith(b'error_') and re.fullmatch(rb'error_[a-zA-Z0-9_]+\n',line):
            raise RuntimeError(line.decode().strip())

    async def prepare(self):
        self.process.stdin.write(b'prepare\n')
        await self.process.stdin.drain()
        await self.expect('ready',50)

    async def ask(self, progress):
        process=self.process
        async with asyncio.timeout(40):
            process.stdin.write(b'ask\n')
            await process.stdin.drain()
            for stage,seconds in [('play',4),('listen',9),('decode',11)]:
                await self.expect(stage,seconds)
                progress(stage)
            line=await process.stdout.readline()
            self.check_error(line)
            answer=line.removesuffix(b'\n')
            if not line.endswith(b'\n') or answer not in _RESULTS:
                raise RuntimeError('问安回执无效')
            return _RESULTS[answer]

    async def thank(self):
        self.process.stdin.write(b'thank\n')
        await self.process.stdin.drain()
        await self.expect('thanked',10)

    async def close(self):
        process=self.process
        if process and process.returncode is None:
            with contextlib.suppress(Exception):
                process.stdin.close()
                await asyncio.wait_for(process.wait(),1)
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):process.kill()
            await process.wait()


def _exchange(tool, port: str) -> str:
    selected = _port(port)
    if tool.connect(selected) != selected:
        raise RuntimeError("小智端口不一致。")
    recognizer = tool.model()
    if recognizer is None:
        raise RuntimeError("本机语音识别不可用。")
    with tool.ram(selected) as wire:
        tool.handshake(wire)
        return _conversation(tool,wire,recognizer)


def _conversation(tool,wire,recognizer,progress=None):
    stages = []

    def stage(step):
        # voice_link reports a final outcome only after BJA1 END.
        stages.append(step)
        if progress and step in ("play", "listen", "decode"):
            progress(step)
        if step == "silent":
            raise _SilentAcknowledged

    try:
        tool.conversation(wire, recognizer, stage)
    except _SilentAcknowledged:
        pass
    if len(stages) != 4 or stages[:3] != ["play", "listen", "decode"]:
        raise RuntimeError("小智回执不完整。")
    outcome = "unclear" if stages[-1] == "context" else stages[-1]
    if outcome not in _RESULTS.values():
        raise RuntimeError("小智回执无法识别。")
    return outcome


@contextlib.contextmanager
def _direct(tool,selected):
    # Only a selected local, USB-connected unit can enter the desktop protocol.
    wire=tool.serial.Serial(port=None,baudrate=115200,timeout=.25,write_timeout=2)
    wire.port=selected
    wire.dtr=wire.rts=False
    with wire:
        wire.reset_input_buffer()
        try:yield wire
        finally:
            with contextlib.suppress(Exception):
                wire.write(b'BJA16 RADIO\n')

def _serve(tool, selected, progress, commands):
    """Persistent RC16 USB protocol. No audio capture until a complete ask command."""
    if tool.connect(selected)!=selected:raise RuntimeError("音箱端口不匹配")
    recognizer=tool.model()
    if recognizer is None:raise RuntimeError("识别不可用")
    # Prime the local inference path with silence, not a recording.
    import numpy as np
    stream=recognizer.create_stream()
    stream.accept_waveform(16000,np.zeros(16000,dtype=np.float32))
    recognizer.decode_stream(stream)
    del stream
    progress("model")
    if commands.readline()!=b'prepare\n':return
    with _direct(tool,selected) as wire:
        while True:
            tool.handshake(wire)
            progress('ready')
            command=commands.readline()
            if command==b'prepare\n':continue
            if command!=b'ask\n':return
            result=_conversation(tool,wire,recognizer,progress)
            progress(result)
            command=commands.readline()
            if command==b'thank\n' and result=='safe':
                tool.send(wire,b'THANK')
                tool.expect(wire,b'PLAY',2)
                tool.expect(wire,b'PLAY_END',7)
                progress('thanked')
                command=commands.readline()
            if command!=b'prepare\n':return


def _worker() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("--once","--live"):
        return 2
    out=sys.stdout.buffer
    def progress(stage):
        out.write((stage+"\n").encode())
        out.flush()
    try:
        selected = _port(sys.argv[2])
        if not (_TOOL / "voice_link.py").is_file():
            return 1
        # This is an isolated subprocess. No transcripts, raw audio, or logs cross back.
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                sys.path.insert(0, str(_TOOL))
                import voice_link
                if sys.argv[1]=="--live":
                    _serve(voice_link,selected,progress,sys.stdin.buffer)
                    return 0
                answer = _exchange(voice_link, selected)
    except Exception as exc:
        if sys.argv[1]=='--live':
            import traceback
            stack=traceback.extract_tb(exc.__traceback__)
            mark='_'.join(str(f.lineno) for f in stack if Path(f.filename).name in ('voice_link.py','speaker15.py'))
            progress('error_'+type(exc).__name__+'_'+mark)
        return 1
    sys.stdout.buffer.write(answer.encode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(_worker())
