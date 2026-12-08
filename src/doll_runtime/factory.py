"""Single current English-only dialogue factory."""
from ._admin343 import AdminDialogue
from meaning326 import reason_options
from ._reactions import options_for

def create_dialogue(**kwargs):
    return AdminDialogue(**kwargs)

def reviewed_reaction(question, text):
    return (reason_options(question,text) or options_for(text))[0], 'app_fallback', None

def create_voice(react=reviewed_reaction, *, dialogue=None):
    from .voice import RuntimeVoiceSession
    return RuntimeVoiceSession(react, dialogue=dialogue)
