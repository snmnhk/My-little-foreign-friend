"""Current English-only hands-free Orange Pi service; PCM is kept in RAM."""
from collections import deque
import copy
from itertools import count
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import wave
import traceback
import dialogue_trace as trace
from asr_policy import secondary_decision
from whisper_policy322 import audio_context, decoder_text
from whisper_diagnostics336 import engine_timings, system_snapshot

from doll_runtime import create_voice
from doll_runtime.language import transcript, allowed, RETRY, is_asr_annotation
from doll_runtime.calls import canonical_call
from doll_runtime._base import name_command
from doll_runtime._english import clean, YES, NO, alias_hits
from board_audio import HERE, STT, speak, prepare_tts

os.umask(0o077)
BASE = Path.home()/'doll-stt-20261117/orangepi-stt'
DEVICE = os.environ.get('DORI_AUDIO_DEVICE','plughw:CARD=Device,DEV=0')
PROFILE_KEYS = ('setup','child','doll','preferences','next_topic','color_likes','preference_history')

class Audio:
    def __init__(self):
        import sherpa_onnx as so
        self.so = so
        self.model = so.OfflineRecognizer.from_sense_voice(
            model=str(STT/'model.int8.onnx'),tokens=str(STT/'tokens.txt'),
            language='en',provider='cpu',use_itn=True,num_threads=8)
        cfg = so.VadModelConfig()
        cfg.sample_rate = 16000
        cfg.silero_vad.model = str(HERE/'silero_vad.onnx')
        cfg.silero_vad.min_silence_duration = .55
        cfg.silero_vad.min_speech_duration = .25
        cfg.silero_vad.max_speech_duration = 12
        self.vadcfg = cfg

    def decode(self, pcm):
        import numpy as np
        started=time.perf_counter()
        stream = self.model.create_stream()
        stream.accept_waveform(16000,pcm.astype('float32')/32768)
        self.model.decode_stream(stream)
        raw = json.loads(str(stream.result))
        return dict(engine='sensevoice',setting='en',tag=raw.get('lang'),text=transcript(raw),
                    raw_text=raw.get('text',''),seconds=time.perf_counter()-started)

    def listen(self, device=DEVICE, timeout=None):
        import numpy as np
        vad = self.so.VoiceActivityDetector(self.vadcfg,buffer_size_in_seconds=30)
        ring = deque(maxlen=500)
        count_samples = 0
        deadline=time.perf_counter()+timeout if timeout is not None else None
        cmd = ['arecord','-q','-D',device,'-t','raw','-f','S16_LE','-r','16000','-c','1']
        with subprocess.Popen(cmd,stdout=subprocess.PIPE) as mic:
            try:
                while vad.empty():
                    chunk = mic.stdout.read(1024)
                    if len(chunk) != 1024:
                        raise OSError('Microphone stream ended')
                    ring.append(chunk)
                    count_samples += 512
                    vad.accept_waveform(np.frombuffer(chunk,dtype='<i2').astype('float32')/32768)
                    if deadline is not None:
                        if vad.is_speech_detected():deadline=time.perf_counter()+timeout
                        elif time.perf_counter()>=deadline+0.35 and vad.empty():return None
                samples = np.frombuffer(b''.join(ring),dtype='<i2')
                origin = count_samples-len(samples)
                start = vad.front.start
                end = start+len(vad.front.samples)
                return samples[max(0,start-2400-origin):min(len(samples),end+2400-origin)]
            finally:
                mic.terminate()
                mic.wait(timeout=5)

def whisper(pcm):
    started=time.perf_counter();context=audio_context(len(pcm));attempts=[]
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        wav = Path(tmp)/'input.wav'
        with wave.open(str(wav),'wb') as f:
            f.setparams((1,2,16000,0,'NONE','not compressed'))
            f.writeframes(pcm.tobytes())
        def decode(ctx):
            environment_before=system_snapshot();tick=time.perf_counter()
            cmd = [str(BASE/'vendor/whisper.cpp/build/bin/whisper-cli'),'-m',str(BASE/'models/ggml-small-q5_1.bin'),
                   '-l','en','-t','4','-nt','-f',str(wav)]
            if ctx:cmd.extend(['-ac',str(ctx)])
            try:
                proc=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=180)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
                attempts.append(dict(audio_ctx=ctx,seconds=time.perf_counter()-tick,error=type(exc).__name__,environment_before=environment_before,environment_after=system_snapshot()))
                raise
            raw=proc.stdout.strip();text=decoder_text(raw)
            attempts.append(dict(audio_ctx=ctx,seconds=time.perf_counter()-tick,nonempty_english=bool(text and allowed(text)),engine=engine_timings(getattr(proc,'stderr','')),environment_before=environment_before,environment_after=system_snapshot()))
            return raw,text
        try:
            raw,text=decode(context)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if not context:raise
            context=0;raw,text=decode(context)
        else:
            if context and (not text or not allowed(text)) and not is_asr_annotation(raw):
                context=0;raw,text=decode(context)
        return dict(engine='whisper',setting='en',tag='en',text=text if allowed(text) else '',
                    raw_text=raw,seconds=time.perf_counter()-started,audio_ctx=context,
                    audio_seconds=len(pcm)/16000,attempts=attempts)

def command(d, text):
    key = canonical_call(text,d.doll,d.setup,d.stage)
    cmd = name_command(key,d.doll or 'dolly')
    if cmd == 'start' and d.stage not in {'idle','resting'}:
        return None
    if cmd:
        return key
    import re
    farewell=bool(re.fullmatch(r'(?:bye[ ,!-]*){1,3}(?:dolly)?',clean(text)))
    if d.stage != 'idle' and (farewell or clean(text) in {'bye','goodbye','i have to go','i need to go','i want a break','stop'}):
        return f'Goodbye, {d.doll or "dolly"}'
    return None

def select_text(d, rows):
    texts = [r['text'] for r in rows if r.get('text') and allowed(r['text'])]
    from doll_runtime._admin343 import admin_request,reset_answer,select_admin_request
    if d.stage=='admin_reset_confirm':
        intents=[reset_answer(t) for t in texts]
        # No destructive vote may win over a missing, unclear, or conflicting decoder.
        if len(rows)<2 or len(texts)!=len(rows) or not intents or None in intents or len(set(intents))!=1:return ''
        return texts[-1]
    if any(admin_request(t) for t in texts):
        return select_admin_request(d,rows)
    # Collapse only whole-utterance repeats corroborated by the primary transcript.
    if len(texts)>=2:
        import re
        tokens=lambda t:re.findall(r"[a-z]+(?:'[a-z]+)?",t.lower())
        a,b=tokens(texts[0]),tokens(texts[-1])
        if a and any(b==a*n for n in [2,3]):return texts[0]
    commands = [command(d,t) for t in texts]
    if any(commands):
        starts = {name_command(t,d.doll or 'dolly') for t in commands if t}
        return next(t for t in commands if t) if len(starts) == 1 else ''
    if d.setup==2 and d.stage not in {'idle','resting','child_name','doll_name','confirm_name'}:
        from doll_runtime._current import control_intent,topic_target,contextual_dislike
        from doll_runtime._english import NEGATIVE,POSITIVE,UNCERTAIN,OTHER
        from meaning326 import help_intent,restart_intent,reason_value
        import re
        controls=[(t,control_intent(t)) for t in texts if control_intent(t)]
        if controls:
            targets={topic_target(d,intent) for t,intent in controls}
            if len(targets)!=1:return ''
            for t in texts:
                if control_intent(t):continue
                if (clean(t) in YES|NO or contextual_dislike(d,t) or help_intent(t) or restart_intent(t)
                    or NEGATIVE.search(t) or POSITIVE.search(t) or UNCERTAIN.search(t) or OTHER.search(t)
                    or re.search(r"\b(?:too|actually|instead)\b",t,re.I)
                    or any(alias_hits(topic,t) for topic in ['food','color'])
                    or reason_value(d.question,t)
                    or (d.item and reason_value('Why do you like '+d.item+'?',t))
                    or re.match(r'^\s*because\b',t,re.I)):
                    return ''
            return controls[-1][0]
    if d.stage in {'reason','new_reason','old_no_reason','related_no_reason','far_reason'} and len(texts)>1:
        from meaning326 import reason_value
        import re
        meanings=[reason_value(d.question,t) for t in texts]
        known=[(t,m) for t,m in zip(texts,meanings) if m]
        if known:
            if any(m!=known[0][1] for _,m in known):return ''
            # An unparsed transcript with negation/degree/correction may carry information
            # absent from the other decoder. Ask again rather than silently delete it.
            if any(m is None and re.search(r"\b(?:not|no|don't|never|too|actually|instead)\b",t,re.I) for t,m in zip(texts,meanings)):return ''
            return known[0][0]
    from meaning326 import help_intent,restart_intent,reason_value
    help_rows=[t for t in texts if help_intent(t)]
    if help_rows:
        # A clear help request may rescue an unrecognized transcript from the other engine.
        # A competing known answer/control remains ambiguous and cannot change memory.
        from doll_runtime._current import control_intent,clear_child_name,contextual_dislike
        for t in texts:
            if help_intent(t):continue
            if clean(t) in YES|NO or contextual_dislike(d,t) or control_intent(t) or restart_intent(t):return ''
            if d.stage=='child_name' and clear_child_name(t):return ''
            if d.topic and (alias_hits(d.topic,t) or d.select_item(t) or ('reason' in d.stage and reason_value(d.question,t))):return ''
        return help_rows[-1]
    if d.stage == 'idle':
        return ''
    from doll_runtime._current import contextual_dislike
    votes = {'yes' if clean(t) in YES else 'no' for t in texts if clean(t) in YES | NO or contextual_dislike(d,t)}
    if len(votes) > 1:
        return ''
    if d.topic and d.stage in {'pick','new_pick','still','related','far','color_compare','color_change_confirm','food_compare'}:
        targets = {item for t in texts for item in alias_hits(d.topic,t)}
        selected = {d.select_item(t) for t in texts} - {None}
        signs = {d.item_polarity(t) for t in texts} - {None} if d.item else set()
        if len(targets) > 1 or len(selected) > 1 or len(signs) > 1:
            return ''
        # Contradictory recognizer polarities for the same item must be clarified.
        from doll_runtime._english import NEGATIVE
        relevant = [t for t in texts if alias_hits(d.topic,t)]
        if relevant and len({bool(NEGATIVE.search(clean(t))) for t in texts}) > 1:
            return ''
        if len(targets) == 1 and relevant:
            # Preserve an observed object instead of choosing a later decoder that lost it.
            # No object is fabricated from the question or profile.
            return relevant[-1]
    if d.stage in {'child_name','doll_name','confirm_name'}:
        from doll_runtime._current import clear_child_name
        candidates=[(r,clear_child_name(r['text'])) for r in rows if r.get('text') and allowed(r['text'])]
        candidates=[(r,n) for r,n in candidates if n]
        if len({n.casefold() for _,n in candidates})>1:return ''
        if candidates:return candidates[-1][0]['text']
    return next((r['text'] for r in reversed(rows) if r.get('text') and allowed(r['text'])), '')

def dispatch_turn(voice,turn,rows):
    """Contain selection/dialogue exceptions and retain the last committed state."""
    d=voice.dialogue
    before=trace.snapshot(d);committed=copy.deepcopy(profile(d))
    text='';phase='selection'
    try:
        text=select_text(d,rows)
        trace.emit('selection',rows=rows,selected_text=text,state=before)
        phase='dialogue'
        return text,voice.dispatch(turn,text)
    except Exception as exc:
        for key,value in {**before,**committed}.items():setattr(d,key,copy.deepcopy(value))
        trace.emit('error',phase=phase,error=repr(exc),traceback=traceback.format_exc(),state=before,recovered=True)
        trace.issue('recoverable_turn_error','Turn failed; state restored and a spoken retry returned.',phase=phase,error=repr(exc))
        if d.stage=='admin_reset_confirm':
            from doll_runtime._admin343 import RESET_QUESTION
            return text,dict(action='speak',reason='recovered_turn_error',stage=d.stage,topic=d.topic,doll=d.doll,
                             lines=[RESET_QUESTION],line_languages=['ko'],admin_reset_prompt=True)
        lines=[] if d.stage=='idle' else [RETRY]+([d.question] if d.question else [])
        return text,dict(action='speak' if lines else 'ignore',reason='recovered_turn_error',stage=d.stage,topic=d.topic,doll=d.doll,lines=lines)

def profile(d):
    return {key: (getattr(d,key).copy() if isinstance(getattr(d,key),(dict,list)) else getattr(d,key)) for key in PROFILE_KEYS}

def store(path, value):
    tmp = path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=True)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)

def play_plan(plan,dialogue):
    first=None
    languages=plan.get('line_languages',['en']*len(plan['lines']))
    for line,lang in zip(plan['lines'],languages):
        from doll_runtime._admin343 import RESET_QUESTION
        admin_prompt=bool(lang=='ko' and plan.get('admin_reset_prompt') and dialogue.stage=='admin_reset_confirm' and line==RESET_QUESTION)
        if admin_prompt:started=speak(line,DEVICE,language='ko',admin_reset=True)
        elif lang=='ko' and plan.get('meaning_help'):started=speak(line,DEVICE,language='ko',meaning_help=True)
        else:started=speak(line,DEVICE)
        if first is None:first=started
    dialogue.arm_post_timer()
    return first

def main():
    import doll
    recorder=trace.configure()
    trace.emit('session_start',code_hashes=trace.code_hashes(HERE),raw_audio_saved=False,
               policy='English input/default output; Korean meaning help and exact admin reset confirmation346; current-only preferences; timed topic-end restart326',log_rotation='5 MiB x 4 files')
    backend=None;d=None;phase='qwen_initialization'
    try:
        backend = doll.Rockchip(HERE/'dori-reaction_w8a8_opt1_cal300.rkllm')
        def react(q,t):
            started=time.perf_counter()
            options=doll.options_for(t,q)
            raw,done = backend.generate(doll.query(q,t,options))
            answer,source = doll.resolve(options,raw,done)
            trace.emit('qwen',question=q,input=t,raw=raw,complete=done,answer=answer,source=source,
                       seconds=time.perf_counter()-started)
            return answer,source,raw
        voice = create_voice(react)
        d = voice.dialogue
        state = Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'dori-dialogue'
        state.mkdir(parents=True,exist_ok=True)
        path = state/'profile.json'
        def admin_reset(new_profile):
            from admin_reset343 import commit_reset
            backup = commit_reset(path,new_profile)
            trace.emit('admin_reset_committed343',backup=backup,new_profile=new_profile)
        d.admin_reset_callback=admin_reset
        if path.exists():
            saved = json.loads(path.read_text(encoding='utf8'))
            for key in PROFILE_KEYS:
                if key in saved:setattr(d,key,saved[key])
        before_normalization=copy.deepcopy(profile(d))
        d.normalize_profile()
        last = profile(d)
        if path.exists() and last!=before_normalization:
            store(path,last)
            trace.emit('profile_normalized326',before=before_normalization,after=last)
        trace.emit('profile_loaded',path=str(path),state=trace.snapshot(d))
        phase='audio_initialization'
        audio = Audio()
        phase='tts_initialization'
        prepare_tts()
        store(HERE/'evidence/service_ready.json',dict(pid=os.getpid(),language='en',output_policy='en-default-ko-meaning-admin-reset',time=time.time()))
        trace.emit('service_ready',pid=os.getpid(),state=trace.snapshot(d))
        print('ready english-only',flush=True)
        for turn_id in count():
            d.expire_rest()
            phase='listening'
            turn=str(turn_id);trace.context(turn)
            print('listening',d.stage,flush=True)
            trace.emit('listening',state=trace.snapshot(d))
            timeout=d.listening_timeout()
            pcm=audio.listen(timeout=timeout) if timeout is not None else audio.listen()
            if pcm is None:
                before=trace.snapshot(d);result=d.on_silence()
                plan=dict(action='speak',**result);d.record_output(plan)
                trace.emit('inactivity_timeout',before=before,after=trace.snapshot(d),seconds=20)
                trace.emit('turn',before=before,after=trace.snapshot(d),selected_text='',rows=[],plan=plan)
                trace.observe(before,trace.snapshot(d),[],'',plan)
                play_plan(plan,d)
                trace.emit('turn_finished',state=trace.snapshot(d),endpoint_to_first_aplay_seconds=None,endpoint_to_end_seconds=None)
                continue
            endpoint=time.perf_counter()
            before=trace.snapshot(d)
            trace.emit('endpoint',state=before,samples=len(pcm),audio_seconds=len(pcm)/16000)
            phase='sensevoice'
            rows = [audio.decode(pcm)]
            trace.emit('recognition',**rows[-1])
            secondary=secondary_decision(d,rows[0],command_detected=bool(command(d,rows[0]['text'])))
            trace.emit('secondary_decision',**secondary,state=before)
            if secondary['run_whisper']:
                phase='whisper'
                rows.append(whisper(pcm))
                trace.emit('recognition',**rows[-1])
            phase='selection_and_dialogue'
            text,plan = dispatch_turn(voice,turn,rows)
            after=trace.snapshot(d)
            trace.emit('turn',before=before,after=after,selected_text=text,rows=rows,plan=plan)
            trace.observe(before,after,rows,text,plan)
            now = profile(d)
            if now != last:
                phase='profile_save'
                store(path,now)
                trace.emit('profile_saved',before=last,after=now)
                last = now
            phase='playback'
            first_playback=play_plan(plan,d)
            trace.emit('turn_finished',state=trace.snapshot(d),
                       endpoint_to_first_aplay_seconds=first_playback-endpoint if first_playback else None,
                       endpoint_to_end_seconds=time.perf_counter()-endpoint)
            print('processed',d.stage,'english-only',flush=True)
    except BaseException as exc:
        trace.emit('error',phase=phase,error=repr(exc),traceback=traceback.format_exc(),
                   state=trace.snapshot(d) if d is not None else None)
        trace.issue('runtime_error','Runtime failed; inspect phase and traceback.',phase=phase,error=repr(exc))
        raise
    finally:
        trace.emit('session_end',phase=phase)
        if backend is not None:backend.model.release()
        recorder.close()

if __name__ == '__main__':
    main()
