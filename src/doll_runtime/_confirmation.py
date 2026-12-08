"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._base import Dialogue, HELP, extract_name, name_command, normalize
NAME_STAGES = ('child_name', 'doll_name')
YES = {'응', '네', '예', '맞아', '맞아요', '응 맞아', '네 맞아요', 'yes', "yes that's right", 'correct'}
NO = {'아니', '아니야', '아니요', '틀렸어', '잘못 들었어', 'no', 'not right'}
SKIP = re.compile("^(?:skip|건너뛰기|건너뛸래|(?:내\\s*)?이름(?:을|은)?\\s*말하고\\s*싶지\\s*않(?:아|아요)|(?:이번엔\\s*)?말하기\\s*싫(?:어|어요)|i (?:don't|don’t) want to say)$")
UNSURE = re.compile("모르겠|못\\s*(?:골|정)|안\\s*떠올|아직|비밀|정하지\\s*않|not sure|haven.t decided|don't know")
OTHER = re.compile('(?:친구|동생|누나|언니|형|오빠|엄마|아빠)(?:의)?\\s*이름|내\\s*(?:친구|동생)|friend.s name|my (?:sister|brother|friend)|(?:말하고|답하기)\\s*싫|(?:이나|나|과|와)\\s+\\S+\\s*중')
EXPLICIT = {'child_name': ('^(?:나를|저를)\\s+(.+?)(?:이라고|라고)\\s*부르면\\s*돼(?:요)?$', '^you (?:may|can) call me (.+)$', '^(?:저는|나는)\\s+(.+?)(?:이라고|라고)\\s*불러\\s*주면\\s*좋겠(?:어|어요)$'), 'doll_name': ('^인형한테\\s+(.+?)(?:이라는|라는)\\s*이름을\\s*주고\\s*싶어(?:요)?$', '^(?:may|can|could) (?:i|we) (?:name|call) you (.+)$', '^i.d like to name you (.+)$')}

class ConfirmingDialogue(Dialogue):
    pending_name = ''

    def name_question(self):
        if self.setup == 0:
            return "Hi! What's your name?"
        return 'What name would you give me?'

    def confirm_question(self):
        return f'Did you say {self.pending_name}?'

    def close(self, reaction='', **details):
        self.pending_name = ''
        return super().close(reaction, **details)

    def finish_name(self, name, react):
        self.pending_name = ''
        self.stage = NAME_STAGES[self.setup]
        return super().handle(f'"{name}"' if name else 'skip', react)

    def handle(self, text, react):
        if self.stage not in (*NAME_STAGES, 'confirm_name'):
            return super().handle(text, react)
        command = name_command(text, self.doll or 'dolly')
        if command or (self.stage in NAME_STAGES and HELP.search(text)):
            return super().handle(text, react)
        value = re.sub('[,，]+\\s*', ' ', normalize(text).replace(chr(8217), chr(39))).rstrip('.!?。').strip()
        if value in ('잠깐 쉴래', 'i want a break'):
            return self.close('Okay.')
        if SKIP.fullmatch(value):
            return self.finish_name('', react)
        if self.stage == 'confirm_name':
            if HELP.search(text):
                return self.result(f"'{self.pending_name}'이 맞는지 물었어.", self.question)
            if value in YES:
                return self.finish_name(self.pending_name, react)
            if value in NO or UNSURE.search(value):
                self.pending_name = ''
                return self.ask(NAME_STAGES[self.setup], self.name_question(), 'Okay.')
            return self.result('Please say yes or no.', self.question)
        if UNSURE.search(value) or OTHER.search(value):
            return self.result('You can say the name or skip.', self.question)
        for pattern in EXPLICIT[self.stage]:
            match = re.fullmatch(pattern, text.strip().rstrip('.!?。').strip(), re.I)
            if match:
                name = extract_name(match[1])
                if name:
                    self.pending_name = name
                    return self.ask('confirm_name', self.confirm_question())
        return super().handle(text, react)
