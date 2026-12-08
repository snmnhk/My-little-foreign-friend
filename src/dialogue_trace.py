"""Private local JSONL diagnostics. No microphone audio is persisted."""
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import uuid

_recorder=None
STATE_FIELDS=('setup','child','doll','preferences','next_topic','stage','topic','item','question',
              'pending_name','pending_preference','comparison_current','pending_color','color_likes','name_skip_counts','name_reasked','retried','excluded','play_object','post_deadline','last_topic','last_english_lines','_admin_before343')

def snapshot(dialogue):
    data={key:getattr(dialogue,key) for key in STATE_FIELDS if hasattr(dialogue,key)}
    return json.loads(json.dumps(data,ensure_ascii=False))

class Recorder:
    def __init__(self,directory,max_bytes=5*1024*1024,backup_count=3):
        self.directory=Path(directory);self.directory.mkdir(parents=True,exist_ok=True)
        self.session=uuid.uuid4().hex
        self.turn=None;self.counts=Counter();self.last_issue=None;self.stalled=0
        self.logger=logging.getLogger('dori.trace.'+self.session)
        self.logger.setLevel(logging.INFO);self.logger.propagate=False
        handler=RotatingFileHandler(self.directory/'events.jsonl',maxBytes=max_bytes,
                                   backupCount=backup_count,encoding='utf8')
        handler.setFormatter(logging.Formatter('%(message)s'))
        self.logger.addHandler(handler)
        try:os.chmod(self.directory/'events.jsonl',0o600)
        except OSError:pass

    def write(self,event,**fields):
        row=dict(time=datetime.now(timezone(timedelta(hours=9))).isoformat(),
                 session=self.session,turn=self.turn,event=event,**fields)
        self.logger.info(json.dumps(row,ensure_ascii=False,default=str))
        self.counts[event]+=1
        return row

    def issue(self,category,message,**fields):
        self.last_issue=self.write('issue',category=category,message=message,**fields)
        self.counts['issue:'+category]+=1
        temp=self.directory/'latest_issue.tmp'
        temp.write_text(json.dumps(self.last_issue,ensure_ascii=False,indent=2),encoding='utf8')
        temp.replace(self.directory/'latest_issue.json')

    def observe(self,before,after,rows,selected,plan):
        rejected=[r for r in rows if not r.get('text') and r.get('raw_text')]
        if not selected and after.get('stage') not in {'idle','resting'}:
            self.issue('no_selected_transcript','No admissible transcript was selected; repeat may be caused by filtering or disagreement.',
                       rejected_count=len(rejected),stage=after.get('stage'))
        if before.get('stage') in {'child_name','doll_name'}:
            from doll_runtime._base import extract_name
            names={extract_name(r.get('text',''),doll=before.get('setup')==1) for r in rows if r.get('text')}-{None}
            if len({n.casefold() for n in names})>1:
                self.issue('name_recognizer_disagreement','Recognizers proposed different names; candidate must be confirmed before storage.',
                           candidates=sorted(names),selected=selected)
        if before.get('stage') in {'child_name','doll_name','confirm_name'} and before.get('stage')==after.get('stage'):
            self.stalled+=1
            if self.stalled==3 or self.stalled%5==0:
                self.issue('name_setup_not_advancing','Name setup stayed in the same stage; inspect recognizer rows and pending name.',
                           repeated_turns=self.stalled,state=after)
        else:self.stalled=0
        status=dict(session=self.session,turn=self.turn,last_state=after,last_selected_text=selected,
                    last_lines=plan.get('lines',[]),event_counts=dict(self.counts),last_issue=self.last_issue,
                    raw_audio_saved=False)
        temp=self.directory/'status.tmp'
        temp.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf8')
        temp.replace(self.directory/'status.json')

    def close(self):
        for handler in list(self.logger.handlers):
            handler.close();self.logger.removeHandler(handler)

def configure(directory=None,**kwargs):
    global _recorder
    if _recorder:_recorder.close()
    if directory is None:
        directory=Path(os.environ.get('XDG_STATE_HOME',str(Path.home()/'.local/state')))/'dori-dialogue/logs'
    _recorder=Recorder(directory,**kwargs)
    return _recorder

def context(turn):
    if _recorder:_recorder.turn=turn

def emit(event,**fields):
    if _recorder:
        try:return _recorder.write(event,**fields)
        except Exception as exc:print('diagnostic write failed:',exc,file=sys.stderr,flush=True)

def issue(category,message,**fields):
    if _recorder:
        try:_recorder.issue(category,message,**fields)
        except Exception as exc:print('diagnostic issue failed:',exc,file=sys.stderr,flush=True)

def observe(*args):
    if _recorder:
        try:_recorder.observe(*args)
        except Exception as exc:print('diagnostic summary failed:',exc,file=sys.stderr,flush=True)

def code_hashes(folder):
    root=Path(folder)
    files=list(root.glob('*.py'))+list((root/'doll_runtime').glob('*.py'))
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
