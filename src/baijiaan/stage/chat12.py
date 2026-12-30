"""Isolated local text generation. No tools, no persistent conversation history."""
import json, sys, threading, re, hashlib
from pathlib import Path
from functools import lru_cache
folder=Path.home()/".baijiaan"/"chat"
gate=threading.Lock()
digest='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
@lru_cache(maxsize=1)
def model():
    file=folder/'Qwen3-0.6B-Q8_0.gguf'
    if file.stat().st_size!=639446688:raise ValueError()
    with file.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError()
    from llama_cpp import Llama
    return Llama(model_path=str(file),verbose=False,n_ctx=2048,n_threads=5,n_batch=256,seed=47)
def turn(role,words):
    words=words[:180].replace('<','〈').replace('>','〉')
    return '<|im_start|>'+role+'\n'+words+'<|im_end|>\n'
def complete(data):
    obj=json.loads(data)
    prompt=turn('system','你是小安，陪一位老人聊家常。用您称呼对方。请紧扣她说的内容自然接话，用口语简短回复。不要代办事情。')
    text=obj['text']
    # Only carry the previous exchange into an elliptical follow-up.
    if obj.get('history') and re.match(r'那|嗯|对[呀啊的]|是的|然后|它|他|她|这个|刚才|接着|还有呢|为什么|怎么做|你说的',text):
        question,reply=obj['history'][-1]
        prompt+=turn('user',question)+turn('assistant',reply)
    prompt+=turn('user',text+'/no_think')+'<|im_start|>assistant\n<think>\n\n</think>\n\n'
    if not gate.acquire(timeout=.25):raise TimeoutError()
    try:
        answer=model()(prompt,temperature=0,repeat_penalty=1.12,max_tokens=96,stop=['<|im_end|>','<|endoftext|>','<'])['choices'][0]['text'].strip()
    finally:gate.release()
    if not answer or re.search(r'(已|帮您|帮你|我来|我会|马上|正在).{0,12}(通知|拨|报警|联系|设置|预约|叫车|转告|发送|提醒|求助)|处方|服用|剂量|救护车|我.{0,3}(闻到|看见|尝到|看到您|帮您打|帮你打)',answer):
        raise ValueError()
    if '昨天' in text and '今天' not in text:
        answer=answer.replace('今天','昨天')
    return answer[:135]
