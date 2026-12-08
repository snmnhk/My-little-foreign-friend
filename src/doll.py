"""Offline reaction selector and dialogue for PC/reference and RK3588."""
import argparse
import json
import sys
from itertools import islice
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from doll_runtime import create_voice
from doll_runtime._reactions import options_for as legacy_options_for, resolve
from meaning326 import reason_options

def options_for(text,question=""):
    return reason_options(question,text) or legacy_options_for(text)

SYSTEM = ("Select the best of the supplied replies to the child's answer. "
          "Prefer a specific reply supported by the answer. "
          "Reply only with the single number of a supplied option.")
DEMO = ('Hi', 'Mina', 'Blue like.', 'Soft.', "Let's talk again.", 'Apples.', 'Sweet.', 'Goodbye, Dolly')


def query(question, text, options=None):
    options = options if options is not None else options_for(text,question)
    menu = '\n'.join(f'{i}. {line}' for i, line in enumerate(options, 1))
    return f"Last question: {question}\nChild's answer: {text}\nOptions:\n{menu}"


class Reference:
    def __init__(self, path):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            path, local_files_only=True, torch_dtype=torch.float16 if device=='cuda' else torch.float32
        ).to(device).eval()

    def generate(self, prompt):
        import torch
        messages = [dict(role='system', content=SYSTEM), dict(role='user', content=prompt)]
        ids = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                                 return_tensors='pt').to(self.model.device)
        with torch.inference_mode():
            output = self.model.generate(ids, attention_mask=torch.ones_like(ids),
                                         do_sample=False, max_new_tokens=8)
        new = output[0, ids.shape[1]:]
        ends = self.model.generation_config.eos_token_id
        return self.tokenizer.decode(new, skip_special_tokens=True).strip(), int(new[-1]) in (
            ends if isinstance(ends, list) else [ends])


class Rockchip:
    def __init__(self, path):
        import rkllm_binding as rk
        meta = json.loads(Path(str(path)+'.json').read_text(encoding='utf-8'))
        if meta['mode'] != 'chat_template' or not meta['system_supported']:
            raise ValueError('Qwen chat_template과 system 지원을 변환 파일에서 확인하세요.')
        self.rk = rk
        self.model = rk.RKLLM(str(path), platform='rk3588', max_context_len=int(meta['max_context']))
        self.model.set_chat_template(meta['system_fmt'].replace('{system}', SYSTEM), meta['prefix'], meta['postfix'])

    def generate(self, prompt):
        text = self.rk.run_inference(self.model, prompt, 'user', False, None, 8).strip()
        return text, self.rk.global_state == self.rk.LLMCallState.RKLLM_RUN_FINISH


def main():
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--hf', type=Path)
    group.add_argument('--rkllm', type=Path)
    ap.add_argument('--voice', action='store_true')
    ap.add_argument('--voice-turns', type=int, help='Stop a microphone test after this many recognized turns.')
    ap.add_argument('--device', default='plughw:4,0')
    ap.add_argument('--report', type=Path, required=True)
    a = ap.parse_args()
    if a.voice_turns is not None and (not a.voice or a.voice_turns < 1):
        ap.error('--voice-turns requires --voice and a positive turn count')
    with a.report.open('x', encoding='utf-8', buffering=1) as out:
        def log(**row):
            line = json.dumps(row, ensure_ascii=False)
            print(line, flush=True)
            out.write(line+'\n')
        start = perf_counter()
        log(event='loading', model=str(a.hf or a.rkllm), input='microphone' if a.voice else 'text')
        backend = Reference(a.hf) if a.hf else Rockchip(a.rkllm)
        log(event='ready', seconds=perf_counter()-start)
        selections = []
        def react(question, text):
            start = perf_counter()
            options=options_for(text,question)
            raw, complete = backend.generate(query(question, text, options))
            line, source = resolve(options, raw, complete)
            selections.append(source)
            log(event='inference', question=question, input=text, raw=raw, source=source,
                reply=line, seconds=perf_counter()-start)
            return line, source, raw
        try:
            voice = create_voice(react)
            if a.voice:
                from board_audio import listen, speak
                endpoint = None
                def mark_endpoint():
                    nonlocal endpoint
                    endpoint = perf_counter()
                turns = islice(listen(a.device, mark_endpoint), a.voice_turns)
            else:
                turns = DEMO
            for index, text in enumerate(turns, 1):
                plan = voice.dispatch(str(index), text)
                log(event='turn', text=text, plan=plan, preferences=dict(voice.dialogue.preferences))
                if a.voice:
                    first_playback = None
                    languages=plan.get('line_languages',['en']*len(plan['lines']))
                    for line,language in zip(plan['lines'],languages):
                        started = speak(line, a.device,language='ko',meaning_help=True) if language=='ko' and plan.get('meaning_help') else speak(line, a.device)
                        if first_playback is None:
                            first_playback = started
                    if first_playback is not None:
                        log(event='playback_completed', turn=index,
                            endpoint_to_first_aplay_seconds=first_playback-endpoint)
            if not a.voice:
                if len(selections)!=2 or any(s!='qwen_selected' for s in selections) or voice.dialogue.preferences.get('color')!='blue' or voice.dialogue.doll!='Dolly':
                    raise RuntimeError('모델 선택 또는 대화 상태 검토 필요')
                log(event='text_smoke_passed')
        finally:
            if isinstance(backend, Rockchip):
                backend.model.release()


if __name__ == '__main__':
    main()
