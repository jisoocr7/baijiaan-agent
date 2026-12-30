"""Local speech capture. Start with server15.py."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
rec=None
def model():
    from sherpa_onnx import OfflineRecognizer
    voice=Path.home()/".baijiaan"/"asr"
    return OfflineRecognizer.from_sense_voice(model=str(voice/"model.int8.onnx"),
        tokens=str(voice/"tokens.txt"),language="zh",use_itn=True,num_threads=3)
def transcribe(data):
    global rec
    import numpy as np
    if rec is None:
        rec=model()
    if not data:return 'ready'
    v=np.frombuffer(data,dtype='<i2').astype('float32')/32768
    v-=np.median(v)
    if np.max(abs(v))<.003:return 'quiet'
    stream=rec.create_stream()
    stream.accept_waveform(16000,v)
    rec.decode_stream(stream)
    return stream.result.text.strip()[:160]
