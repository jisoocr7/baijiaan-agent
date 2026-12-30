"""Short Chinese speech for RC13, local processing only."""
import io, sys, wave, re, threading
from pathlib import Path
from functools import lru_cache

ROOT = Path.home()/".baijiaan"/"tts"
_gate = threading.RLock()
def _file(name):
    path=ROOT/name
    if not path.is_file():raise FileNotFoundError(name)
    return str(path)

@lru_cache(maxsize=1)
def _load():
    lib = str(ROOT.parent/'晨间问安'/'voice'/'lib')
    if lib not in sys.path:sys.path.append(lib)
    import sherpa_onnx as so
    kokoro=so.OfflineTtsKokoroModelConfig(
        model=_file("model.onnx"),voices=_file("voices.bin"),tokens=_file("tokens.txt"),
        lexicon=_file('lexicon-zh.txt'))
    cfg=so.OfflineTtsModelConfig(kokoro=kokoro,num_threads=4,debug=False,provider='cpu')
    data=so.OfflineTtsConfig(model=cfg,max_num_sentences=2,silence_scale=.55)
    if not data.validate():raise ValueError('TTS configuration')
    return so.OfflineTts(data)

def engine():
    with _gate:return _load()

def _spoken(text):
    digits='零一二三四五六七八九'
    def number(n):
        if n<10:return digits[n]
        tens,ones=divmod(n,10)
        return (digits[tens] if tens>1 else '')+'十'+(digits[ones] if ones else '')
    def clock(m):
        hour,minute=map(int,m.groups())
        tail='整' if not minute else ('零' if minute<10 else '')+number(minute)+'分'
        return number(hour)+'点'+tail
    msg=re.sub(r'[“”「」*#<>\r\n]','',text)
    msg=re.sub(r'(?<!\d)([01]?\d|2[0-3])[:：]([0-5]\d)(?!\d)',clock,msg)
    msg=re.sub(r'(?<!\d)([0-9]{1,2})(?=[月日号])',lambda m:number(int(m.group())),msg)
    return msg.translate(str.maketrans('0123456789',digits))

def synthesize(text):
    if not isinstance(text,str) or not 1<=len(text)<=140:raise ValueError()
    if not re.search(r'[一-龥]',text):raise ValueError()
    if not _gate.acquire(timeout=.8):raise TimeoutError()
    try:
        import numpy as np
        msg=_spoken(text)
        voice=engine()
        audio=voice.generate(msg,sid=47,speed=.995)
        x=np.asarray(audio.samples,dtype=np.float32)
        if not len(x) or np.max(np.abs(x))<.001:raise ValueError()
        x=np.clip(x*.90/np.max(np.abs(x)),-1,1)
        out=io.BytesIO()
        with wave.open(out,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(audio.sample_rate)
            w.writeframes((x*32767).astype('<i2').tobytes())
        return out.getvalue()
    finally:_gate.release()
