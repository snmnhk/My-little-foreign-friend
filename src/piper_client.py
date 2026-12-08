"""Synchronous client for a resident, separately installed Piper process."""
import atexit
import json
import os
from pathlib import Path
import select
import subprocess
import threading

class PiperClient:
    def __init__(self):
        self.process=None
        self.lock=threading.RLock()
        self.ready=None
        atexit.register(self.close)

    def read(self,timeout):
        if not select.select([self.process.stdout],[],[],timeout)[0]:
            raise TimeoutError('Piper worker response timeout')
        line=self.process.stdout.readline()
        if not line:
            raise RuntimeError('Piper worker stopped')
        return json.loads(line)

    def start(self):
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                return self.ready
            python=Path(os.environ.get('DORI_TTS_PYTHON',str(Path.home()/'tts-review-285/.venv/bin/python')))
            worker=Path(__file__).with_name('piper_worker.py')
            self.process=subprocess.Popen([str(python),'-u','-B',str(worker)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
            try:
                self.ready=self.read(45)
                if self.ready.get('event')!='ready':
                    raise RuntimeError('Piper worker is not ready')
                return self.ready
            except BaseException:
                self.close();raise

    def synthesize_meaning(self,text):
        return self._synthesize(text,'synthesize_meaning')

    def synthesize(self,text):
        return self._synthesize(text,'synthesize')

    def _synthesize(self,text,op):
        with self.lock:
            self.start()
            self.process.stdin.write(json.dumps(dict(op=op,text=text))+'\n')
            self.process.stdin.flush()
            reply=self.read(30)
            if not reply.get('ok'):
                raise ValueError(reply.get('error','Piper synthesis failed'))
            path=Path(reply['path']).resolve()
            cache=Path(os.environ.get('DORI_TTS_CACHE',str(Path.home()/'.cache/dori-piper-v1'))).resolve()
            if path.parent!=cache or path.suffix!='.wav' or not path.is_file():
                raise RuntimeError('Invalid Piper output path')
            return reply

    def close(self):
        with self.lock:
            process=self.process;self.process=None
            if process is not None and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill();process.wait(timeout=5)
