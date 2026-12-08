"""Resident English Piper worker. JSONL requests in, JSONL replies out; no playback."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import wave

import numpy as np
import sherpa_onnx as so
from piper_phonemize import phonemize_espeak
from doll_runtime.language import allowed

BASE=Path(os.environ.get('DORI_TTS_ASSETS',str(Path.home()/'tts-review-285')))
MODEL=BASE/'vits-piper-en_US-lessac-medium'
CACHE=Path(os.environ.get('DORI_TTS_CACHE',str(Path.home()/'.cache/dori-piper-v1')))
GAIN=.5662239622004726
PACE=.8  # Preserve legacy Korean cache identity.
EN_PACE=.72
EN_GAIN=.8

def valid(text):
    return isinstance(text,str) and 0<len(text)<=240 and allowed(text) and '\n' not in text

def main():
    os.umask(0o077)
    start=time.perf_counter()
    expected=json.loads((BASE/'model_manifest.json').read_text())['model_sha256']
    digest=hashlib.sha256((MODEL/'en_US-lessac-medium.onnx').read_bytes()).hexdigest()
    if digest!=expected:
        raise RuntimeError('Piper model checksum mismatch')
    CACHE.mkdir(parents=True,exist_ok=True)
    config=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(
        model=str(MODEL/'en_US-lessac-medium.onnx'),tokens=str(MODEL/'tokens.txt')),
        num_threads=2,provider='cpu'))
    if not config.validate():
        raise RuntimeError('Piper model configuration is invalid')
    tts=so.OfflineTts(config)
    korean_tts=None;korean_digest=None
    settings=json.dumps(dict(model=digest,phonemizer='piper-phonemize-1.1.0',pace=PACE,gain=GAIN,version=1),sort_keys=True)
    english_settings=json.dumps(dict(model=digest,phonemizer='piper-phonemize-1.1.0',pace=EN_PACE,gain=EN_GAIN,version=1),sort_keys=True)
    print(json.dumps(dict(event='ready',pid=os.getpid(),seconds=time.perf_counter()-start,pace=EN_PACE,gain=EN_GAIN)),flush=True)
    for line in sys.stdin:
        try:
            request=json.loads(line)
            if request.get('op')=='close':
                break
            text=request.get('text')
            korean=request.get('op')=='synthesize_meaning'
            if korean:
                if not isinstance(text,str) or not 0<len(text)<=600 or not re.search('[가-힣]',text) or '\n' in text:
                    raise ValueError('Expected one Korean meaning explanation')
                if korean_tts is None:
                    root=Path.home()/'tts-meaning-326';ko=root/'tts-ko'
                    korean_digest=hashlib.sha256((ko/'model.onnx').read_bytes()).hexdigest()
                    if korean_digest!=json.loads((root/'manifest326.json').read_text())['model_sha256']:raise RuntimeError('Korean model checksum mismatch')
                    ko_cfg=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=str(ko/'model.onnx'),tokens=str(ko/'tokens.txt')),num_threads=2,provider='cpu'))
                    if not ko_cfg.validate():raise RuntimeError('Invalid Korean model')
                    korean_tts=so.OfflineTts(ko_cfg)
            elif request.get('op')!='synthesize' or not valid(text):raise ValueError('Expected one English utterance')
            start=time.perf_counter()
            key=hashlib.sha256(((settings if korean else english_settings)+'\n'+('ko:'+str(korean_digest)+'\n' if korean else '')+text).encode()).hexdigest()
            dest=CACHE/(key+'.wav')
            hit=dest.is_file()
            if not hit:
                generation=so.GenerationConfig()
                generation.sid=0;generation.speed=1.0
                generation.phoneme_codepoints=[[ord(c) for c in sentence]
                    for sentence in phonemize_espeak(text,'ko' if korean else (tts.lang or 'en-us'))]
                audio=(korean_tts if korean else tts).generate('',generation)
                values=np.asarray(audio.samples,dtype=np.float32)
                if not values.size or not np.isfinite(values).all():
                    raise RuntimeError('No valid Piper audio was generated')
                with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
                    original=Path(tmp)/'original.wav';paced=Path(tmp)/'paced.wav'
                    with wave.open(str(original),'wb') as f:
                        f.setparams((1,2,audio.sample_rate,0,'NONE','not compressed'))
                        f.writeframes((np.clip(values,-1,1)*32767).astype('<i2').tobytes())
                    subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(original),'-af',f'atempo={1.0 if korean else EN_PACE}',
                                    '-acodec','pcm_s16le',str(paced)],check=True,timeout=20,
                                   stdout=subprocess.DEVNULL)
                    with wave.open(str(paced)) as f:
                        rate=f.getframerate()
                        raw=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')
                    adjusted=np.clip(raw*(GAIN if korean else EN_GAIN),-32768,32767).astype('<i2')
                    temp=dest.with_suffix('.tmp')
                    with wave.open(str(temp),'wb') as f:
                        f.setparams((1,2,rate,0,'NONE','not compressed'));f.writeframes(adjusted.tobytes())
                    temp.replace(dest)
            with wave.open(str(dest)) as f:
                duration=f.getnframes()/f.getframerate();rate=f.getframerate()
            print(json.dumps(dict(ok=True,path=str(dest),pid=os.getpid(),cache_hit=hit,
                                  seconds=time.perf_counter()-start,audio_seconds=duration,sample_rate=rate)),flush=True)
        except Exception as exc:
            print(json.dumps(dict(ok=False,error=str(exc),pid=os.getpid())),flush=True)

if __name__=='__main__':
    main()
