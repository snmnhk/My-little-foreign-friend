"""English whole-utterance calls; preserve the approved standalone Hi rule."""
import re
from .language import allowed

ADDRESS = re.compile(r"hi[ ,]+[a-z]+(?:[-'][a-z]+)*(?: +[a-z]+(?:[-'][a-z]+)*)?", re.I)

def canonical_call(text, doll, setup=None, stage=None):
    if not allowed(text):
        return ''
    value = text.strip(' .,!?:')
    if value.casefold() in {'hi','hello','hey'}:
        return 'Hi, ' + (doll or 'dolly')
    if stage in {'idle', 'resting'} and (value.casefold() in {'hi','hello','hey','good morning','good afternoon','good evening'} or (setup == 2 and ADDRESS.fullmatch(value))):
        return 'Hi, ' + (doll or 'dolly')
    return text
