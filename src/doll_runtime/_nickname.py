"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._skip import SkipReviewDialogue
from ._base import extract_name
ROLE_NICKNAMES = {'친구', '동생', '언니', '누나', '형', '오빠', '주인공'}
TOKEN = "(?P<name>[가-힣]{1,12}?|[A-Za-z][A-Za-z\\'-]{0,23}?)"
PATTERNS = {0: ['(?:나를|저를)\\s+' + TOKEN + '(?:이라고|라고)\\s*불러\\s*줘', '내\\s*별명은\\s*' + TOKEN + '(?:이야|야)'], 1: ['(?:너|네)\\s*이름은\\s*' + TOKEN + '(?:으)?로\\s*할래', '너를\\s+' + TOKEN + '(?:이라고|라고)\\s*부를게']}

def explicit_nickname(text, target):
    value = text.strip().rstrip('.!。').strip()
    for pattern in PATTERNS[target]:
        match = re.fullmatch(pattern, value)
        if match:
            name = match['name']
            if name in ROLE_NICKNAMES or extract_name(name) == name:
                return name
    return None

class NicknameReviewDialogue(SkipReviewDialogue):

    def handle(self, text, react):
        if self.stage in ('child_name', 'doll_name', 'confirm_name'):
            name = explicit_nickname(text, self.setup)
            if name:
                if self.pending_name and self.pending_name != name:
                    return self.reask_name()
                self.pending_name = name
                return self.ask('confirm_name', self.confirm_question())
        return super().handle(text, react)

    def finish_name(self, name, react):
        if name in ROLE_NICKNAMES and self.stage == 'confirm_name' and (self.pending_name == name):
            self.pending_name = ''
            self.name_skip_counts[self.setup] = 0
            self.name_reasked = False
            if self.setup == 0:
                self.child = name
                self.setup = 1
                return self.ask('doll_name', self.name_question(), f'Nice to meet you, {name}!')
            self.doll = name
            self.setup = 2
            return self.start_next_topic(prefix=f'{name}! Thank you.')
        return super().finish_name(name, react)
