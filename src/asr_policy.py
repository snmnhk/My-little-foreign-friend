"""Conditional secondary ASR, including bounded short reason shortcuts321."""
from doll_runtime._current import clear_child_name,control_intent
from doll_runtime._english import clean,YES,NO
from reason_shortcuts321 import clear_reason
from meaning326 import help_intent,restart_intent

def english_primary(primary):
    return str(primary.get('tag','')).strip().lower() in {'en','<|en|>'}

def secondary_decision(dialogue,primary,command_detected=False):
    from doll_runtime._admin343 import admin_request
    if dialogue.stage=='admin_reset_confirm' or admin_request(primary.get('text','')):
        return dict(run_whisper=True,reason='admin reset requires corroborated explicit voice confirmation343')
    if command_detected:return dict(run_whisper=False,reason='existing command shortcut')
    text=primary.get('text','')
    if english_primary(primary) and getattr(dialogue,'can_explain',lambda t:False)(text):
        return dict(run_whisper=False,reason='meaning request for last output326')
    if dialogue.stage!='idle' and english_primary(primary):
        if help_intent(text):return dict(run_whisper=False,reason='explicit English meaning request326')
        if restart_intent(text):return dict(run_whisper=False,reason='explicit talk-again request326')
        if dialogue.stage in {'topic_end','restart_confirm'} and clean(text) in {'again','again please'}:
            return dict(run_whisper=False,reason='post-topic talk-again fragment326')
        if dialogue.stage=='restart_confirm' and clean(text) in YES|NO:
            return dict(run_whisper=False,reason='explicit restart confirmation326')
    if dialogue.stage not in {'idle','resting'} and english_primary(primary) and clean(text) in {'hi','hello','hey'}:
        return dict(run_whisper=False,reason='greeting repeats the current question')
    if dialogue.setup==2 and dialogue.stage not in {'idle','resting','child_name','doll_name','confirm_name'} and english_primary(primary):
        if control_intent(text):return dict(run_whisper=False,reason='explicit food/color topic control')
        if dialogue.topic=='color' and dialogue.stage in {'pick','new_pick'}:
            color=dialogue.select_item(text)
            if color and clean(text) in {color,'i like '+color,'i like '+color+' color',color+' like','like '+color}:
                return dict(run_whisper=False,reason='clear positive color answer',candidate=color)
    if dialogue.stage=='child_name':
        name=clear_child_name(text)
        if name:return dict(run_whisper=False,reason='one clear English name registers directly',candidate=name)
    binary_stage=(dialogue.stage in {'color_compare','color_change_confirm'} or (dialogue.stage=='still' and dialogue.topic=='color'))
    if binary_stage and english_primary(primary) and clean(text) in YES|NO:
        return dict(run_whisper=False,reason='unambiguous English yes/no in a color question')
    if english_primary(primary):
        reason=clear_reason(dialogue,text)
        if reason:return dict(run_whisper=False,reason='clear short reason in the current question',**reason)
    return dict(run_whisper=True,reason='secondary recognition retained for unresolved speech')
