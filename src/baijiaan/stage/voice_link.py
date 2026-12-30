"""Local-only, one-shot voice rehearsal. The S3 runs an ESP-IDF RAM image."""
from pathlib import Path
import contextlib, io, sys, time, zlib, re, hashlib, unicodedata
ROOT = Path.home()/".baijiaan"/"ram"
VOICE = ROOT.parent/"asr"
import serial, esptool
from serial.tools.list_ports import comports

class Fault(Exception): pass
class MicSilentFault(Fault): pass
class MicClipFault(Fault): pass
class MicDropFault(Fault): pass

def check(ok, why):
    if not ok: raise Fault(why)

def image(folder=ROOT):
    data=(folder/'bja_voice.bin').read_bytes()
    check(hashlib.sha256(data).hexdigest()==(folder/'ram.sha256').read_text().strip(),'程序校验失败')
    img=esptool.bin_image.LoadFirmwareImage('esp32s3',data)
    check(img.checksum==img.calculate_checksum() and img.append_digest and img.stored_digest==img.calc_digest,'镜像不完整')
    ranges=((0x40370000,0x403e0000),(0x3fc88000,0x3fcf0000),(0x50000000,0x50002000))
    check(0x40370000<=img.entrypoint<0x403e0000,'启动地址异常')
    for seg in img.segments:
        check(any(a<=seg.addr and seg.addr+len(seg.data)<=b for a,b in ranges),'检测到非内存区域')
    return data

def connect(which):
    candidates=[p.device for p in comports() if (p.vid,p.pid)==(0x303A,0x1001) and (not which or which.upper()==p.device)]
    check(len(candidates)>0,'没有识别到小智，请检查 MCU USB 数据线')
    check(len(candidates)==1,'接了多块板，请分别指定小智和传感器串口')
    return candidates[0]

@contextlib.contextmanager
def ram(port,folder=ROOT):
    data=image(folder)
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        chip=esptool.detect_chip(port,115200,connect_attempts=2)
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            check(chip.CHIP_NAME=='ESP32-S3' and not chip.IS_STUB,'所选端口不是小智 S3，已停止')
            check(not chip.get_secure_boot_enabled() and not chip.get_flash_encryption_enabled(),'芯片保护状态不符')
            esptool.attach_flash(chip)
            check(esptool.detect_flash_size(chip)=='16MB','闪存容量与原机不符')
            chip.ESP_RAM_BLOCK=0x800
            esptool.load_ram(chip,data)
        wire=chip._port
        wire.timeout=.25
        wire.write_timeout=1
        yield wire
    finally:
        chip._port.close()

def send(wire,cmd):
    wire.write(b'BJA1 '+cmd+b'\n')

def expect(wire,word,limit):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        line=wire.read_until(b'\n',64)
        if line==b'BJA1 '+word+b'\n':return
        if b'FAULT' in line:raise Fault('小智初始化、收音或播放异常')
    raise Fault('未收到设备回执，请检查连接')

def handshake(wire):
    for _ in range(12):
        send(wire,b'HELLO')
        line=wire.read_until(b'\n',64)
        if line==b'BJA1 READY\n':
            time.sleep(.25)
            wire.reset_input_buffer()
            return
        if b'FAULT' in line:raise Fault('请检查小屏幕和音频模块')
        time.sleep(.25)
    raise Fault('小智未进入问安模式，请重新上电')

class Arrival:
    """One bench test of two boards. Never infer who arrived or left."""
    def __init__(self):
        self.position=None
        self.closed=None
        self.frame=None
        self.last_seen=None
        self.done=False
    @property
    def phase(self):
        if self.frame is None:return 'sync'
        if self.closed is not None:return 'radar'
        if self.position=='open':return 'close'
        if self.position=='closed':return 'door'
        return 'baseline'
    def feed(self,line,now):
        if self.done:return False
        if 'C3 启动' in line:
            self.__init__()
            return False
        if line=='[采集] 雷达断流':raise Fault('雷达数据中断')
        if self.last_seen is not None and now-self.last_seen>20:raise Fault('雷达读数未更新')
        if self.closed is not None and now-self.closed>20:raise Fault('合门后未收到新的有人信号')
        if line=='[采集] 门开':
            self.position='open'
            self.closed=None
        if line=='[采集] 门关':
            if self.position=='open' and self.frame is not None:
                self.closed=now
            self.position='closed'
        m=re.fullmatch(r'\[采集\] 雷达([有无])人 运动 \d+ 静止 \d+ 帧 ([1-9]\d*)',line)
        if m:
            seq=int(m[2])
            if self.frame is not None and seq<self.frame:raise Fault('传感器已重启，请重新同步')
            if self.frame==seq:return False
            self.frame=seq
            self.last_seen=now
            if self.closed is not None and now>=self.closed and m[1]=='有':
                self.done=True
                return True
        return False

def arrival(port,show):
    gate=Arrival()
    with serial.Serial(port=None,baudrate=115200,timeout=.4) as sensor:
        sensor.port=port
        sensor.dtr=False
        sensor.rts=False
        sensor.open()
        sensor.reset_input_buffer()
        show(gate.phase)
        start=time.monotonic()
        end=start+240
        while time.monotonic()<end:
            event=sensor.read_until(b'\n',200).decode('utf8',errors='ignore').strip()
            now=time.monotonic()
            previous=gate.phase
            triggered=gate.feed(event,now)
            if event in ('[采集] 门开','[采集] 门关') or event.startswith('[采集] 雷达') or 'C3 启动' in event:
                print('%.1fs'%(now-start),gate.position,'frame',gate.frame,'phase',gate.phase,'trigger',triggered,flush=True)
            if triggered:return
            if previous!=gate.phase:show(gate.phase)
            if gate.frame is None and now-start>30:raise Fault('没有收到雷达数据，请检查传感器')
        raise Fault('本轮未收到完整的分开、合上和有人信号')

def model():
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(VOICE/'model.int8.onnx'),tokens=str(VOICE/'tokens.txt'),
        language='zh',use_itn=True,num_threads=3)

_OK = r'(?:我|俺)?(?:身体|身上)?(?:没事儿?|没啥事儿?|木事儿?|没啥问题|平安|挺好的?|很好|好好的|好着|好得很|好得嘞|挺得劲儿?)(?:了|啊|呀|嘞|呢|哩|咧|勒|哟|啦|着呢)?'
_DAILY = (r'(?:我|俺)?(?:今天|今儿[个各]?|今个儿?)?(?:刚才?|刚刚|就是|只是)?'
          r'(?:起晚了(?:一会儿?就去烧水)?|睡了个懒觉|不烧水了?|一会儿?就去烧水|'
          r'(?:去|在)院[子儿]里?(?:浇花|转了?一?圈|走走)?了?|从院[子儿]里?回来啦?了?)')

def intent(text):
    msg=re.sub(r"[\s,.!，。！、'’]+","",unicodedata.normalize('NFKC',text).casefold())
    if re.search(r'救命|求助|救我|帮帮|帮我(?:叫|喊|联系|打)|摔(?:倒|了|跤)|胸[疼痛]|头晕|起不来|难受|不舒[服坦]|不得劲|(?<![不没无])需要(?:你们?)?帮[助忙]|help',msg):
        return 'help'
    # Preserve questions, negations and unknown clauses. A daily activity alone
    # is a response, but is insufficient to close an outstanding check-in.
    msg=re.sub(r'^(?:哎呀|哎|诶|唉|嗯|啊|小安){1,3}','',msg)
    if re.fullmatch(fr'{_OK}(?:(?:你|您)?(?:不用担心|别担心|放心吧|甭担心))?',msg):return 'safe'
    if re.fullmatch(r'(?:(?:我|俺)?没事儿?(?:了|啊|呀|嘞)?){2,3}',msg):return 'safe'
    if re.fullmatch(fr'{_OK}(?:{_DAILY})?|{_DAILY}{_OK}|imok(?:ay)?|imfine',msg):return 'safe'
    if re.fullmatch(_DAILY,msg):return 'context'
    return 'unclear'

def recognize(rec,pcm,caption=None):
    import numpy as np
    samples=np.frombuffer(pcm,'<i2').astype(np.float32)/32768
    check(len(samples)==96000,'收音长度异常')
    # Discard the microphone power-up transient. Do not keep audio or transcript.
    stable=samples[1600:].copy()
    stable-=np.median(stable)
    peak=float(np.max(np.abs(stable)))
    clipping=float(np.mean(np.abs(stable)>.99))
    frames=stable.reshape(-1,320)
    energy=np.std(frames,axis=1)
    floor=float(np.percentile(energy,15))
    print('麦克风检查 | 峰值 %.4f | 底噪 %.5f | 削波 %.2f%%'%(peak,floor,clipping),flush=True)
    if float(np.std(stable))<=0.00002:raise MicSilentFault('麦克风没有有效输入')
    if clipping>=.15:raise MicClipFault('麦克风输入过载')
    if np.mean(energy==0)>=.5:raise MicDropFault('麦克风信号不连续')
    if peak<.004:return 'silent'
    # Keep all clauses, including any quiet request for help. Trim only outside them.
    voiced=np.flatnonzero(energy>max(.001,3*floor))
    if len(voiced)<4:return 'silent' if peak<.025 else 'unclear'
    left=max(0,(int(voiced[0])-20)*320)
    right=(int(voiced[-1])+21)*320
    samples=stable[left:right].copy()
    samples-=np.mean(samples)
    samples*=min(10.,.85/max(.001,float(np.max(np.abs(samples)))))
    s=rec.create_stream()
    s.accept_waveform(16000,samples)
    rec.decode_stream(s)
    if not s.result.text.strip():return 'unclear'
    if caption:caption(s.result.text.strip())
    print('本机识别 | 字符数',len(s.result.text.strip()),flush=True)
    return intent(s.result.text)

def conversation(wire,rec,show,meter=None,caption=None):
    send(wire,b'ASK' if rec is not None else b'SPEAK')
    expect(wire,b'PLAY',2)
    show('play')
    expect(wire,b'PLAY_END',7)
    if rec is None:
        show('played')
        return
    expect(wire,b'MIC 192000',2)
    show('listen')
    wire.timeout=1.5
    try:
        chunks=[]
        for index in range(30):
            chunk=wire.read(6400)
            check(len(chunk)==6400,'收音中断')
            chunks.append(chunk)
            if meter:meter(index,chunk)
        pcm=b''.join(chunks)
        check(wire.read(4)==zlib.crc32(pcm).to_bytes(4,'little'),'收音数据损坏')
    finally:wire.timeout=.25
    expect(wire,b'MIC_END',2)
    show('decode')
    outcome=recognize(rec,pcm,caption)
    send(wire,b'UNCLEAR' if outcome=='context' else outcome.upper().encode())
    expect(wire,b'END',2)
    show(outcome)
    if outcome=='silent':
        time.sleep(5)
        show('phone')
        time.sleep(5)
        show('family')
