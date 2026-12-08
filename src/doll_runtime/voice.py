"""English input; Korean output for meaning help and the exact admin reset prompt."""
from ._voice_base import VoiceSession
from .factory import create_dialogue
from .calls import canonical_call
from .language import allowed,RETRY

class RuntimeVoiceSession(VoiceSession):
    def __init__(self,react,*,dialogue=None):
        super().__init__(react,dialogue=create_dialogue() if dialogue is None else dialogue)

    def dispatch(self,event_id,text,*,final=True,playback_active=False,device_audio=False):
        if isinstance(text,str) and not allowed(text):
            plan=super().dispatch(event_id,'',final=final,playback_active=playback_active,device_audio=device_audio)
            if plan.get('reason')=='empty_or_overlong' and not playback_active and self.dialogue.stage!='idle':
                if self.dialogue.stage in {'child_name','doll_name','confirm_name'}:
                    self.dialogue.ask('child_name','What is your name?');lines=['What is your name?']
                else:lines=[RETRY]+([self.dialogue.question] if self.dialogue.question else [])
                plan.update(action='speak',reason='no_clear_transcript',lines=lines)
        else:
            plan=super().dispatch(event_id,canonical_call(text,self.dialogue.doll,self.dialogue.setup,self.dialogue.stage),
                final=final,playback_active=playback_active,device_audio=device_audio)
            if plan.get('reason')=='already_active' and final and not playback_active and not device_audio:
                plan.update(action='speak',reason='repeat_current_question',lines=[RETRY]+([self.dialogue.question] if self.dialogue.question else []))
        if self.dialogue.stage=='admin_reset_confirm' and plan.get('action') in {'speak','stop_then_speak'} and plan.get('lines') and not plan.get('meaning_help'):
            from ._admin343 import RESET_QUESTION
            plan.update(lines=[RESET_QUESTION],line_languages=['ko'],admin_reset_prompt=True)
        self.dialogue.record_output(plan)
        return plan
