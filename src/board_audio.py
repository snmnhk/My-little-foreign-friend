"""English Piper; Korean meaning help and the approved short admin reset prompt."""
from pathlib import Path
from time import perf_counter
import re,subprocess
from doll_runtime.language import allowed,RETRY
from piper_client import PiperClient
import dialogue_trace as trace
HERE=Path(__file__).resolve().parent
STT=Path.home()/'doll-stt-20261117/orangepi-stt/models/sensevoice'
_client=PiperClient()
def prepare_tts():
    ready=_client.start()
    trace.emit('tts_ready',worker_pid=ready.get('pid'),seconds=ready.get('seconds'),pace=ready.get('pace'))
    # Load and validate Korean synthesis before marking service ready.
    _client.synthesize_meaning('다시 한 번 말해 줄래?')
    return ready
def speak(text,device,language='en',meaning_help=False,admin_reset=False):
    from doll_runtime._admin343 import RESET_QUESTION
    admin_prompt=bool(admin_reset and text==RESET_QUESTION)
    korean=(language=='ko' and (meaning_help or admin_prompt) and isinstance(text,str) and bool(re.search('[가-힣]',text)))
    if korean:reply=_client.synthesize_meaning(text)
    else:
        if not allowed(text):text=RETRY
        reply=_client.synthesize(text)
    trace.emit('tts_prepared',text=text,language='ko' if korean else 'en',cache_hit=reply['cache_hit'],worker_pid=reply['pid'],
        seconds=reply['seconds'],audio_seconds=reply['audio_seconds'],sample_rate=reply['sample_rate'],admin_reset_prompt=admin_prompt)
    start=perf_counter();trace.emit('playback_started',text=text,language='ko' if korean else 'en',device=device,monotonic=start)
    subprocess.run(['aplay','-q','-D',device,reply['path']],check=True)
    trace.emit('playback_finished',text=text,seconds=perf_counter()-start);return start
def listen(device,on_endpoint=None):
    from handsfree import Audio
    audio=Audio()
    while True:
        pcm=audio.listen(device)
        if on_endpoint:on_endpoint()
        yield audio.decode(pcm)['text']
