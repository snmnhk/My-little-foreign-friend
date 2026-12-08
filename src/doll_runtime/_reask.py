from .calls import canonical_call
"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._names import NameReviewDialogue, UNCERTAIN, SKIP_REVIEW
from ._confirmation import UNSURE, SKIP
from ._base import HELP, extract_name, name_command, normalize
EXTRA_SKIP = re.compile("^(?:건너뛰자|넘어가자|다음으로|이름 없이 시작해도 돼[.,]? 내 소개는 생략하자|호칭은 붙이지 말고 그냥 놀이를 시작하자|let['’]s skip your name and play|i['’]d rather keep my name private; ask the next question)$", re.I)
REASK_CONTEXT = re.compile("책\\s*속|주인공|친구|동생|언니|누나|형의|오빠|classmate|my (?:sister|brother|friend)|reading a name|출력|따라\\s*말|취소|없었던|cancel|changed my mind|not that name|don['’]t want that name|동시에|둘\\s*다|\\bboth\\b|아니고|말고|^not\\s|^no[, ]|^아니(?:야|요)?[, ]|new nickname", re.I)

class ReaskDialogue(NameReviewDialogue):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name_skip_counts = [0, 0]
        self.name_reasked = False

    def reask_name(self, prefix='Okay.'):
        self.pending_name = ''
        self.name_reasked = True
        return self.ask(('child_name', 'doll_name')[self.setup], self.name_question(), prefix)

    def finish_name(self, name, react):
        if not name:
            target = self.setup
            self.pending_name = ''
            self.name_skip_counts[target] += 1
            if self.name_skip_counts[target] == 1:
                return self.reask_name('You can skip this if you want.')
            self.name_reasked = False
            if target == 1:
                self.doll = '도리'
                self.setup = 2
                return self.start_next_topic(prefix='Then call me Dori! 그럼 나를 도리라고 불러 줘!')
        else:
            self.name_skip_counts[self.setup] = 0
            self.name_reasked = False
        return super().finish_name(name, react)

    def handle(self, text, react):
        text = canonical_call(text, self.doll, self.setup, self.stage)
        if self.stage not in ('child_name', 'doll_name', 'confirm_name'):
            return super().handle(text, react)
        if name_command(text, self.doll or 'dolly') or HELP.search(text):
            return super().handle(text, react)
        value = normalize(text).rstrip('.!?。')
        skip_value = re.sub('[,，]+\\s*', ' ', value.replace('’', "'")).strip()
        if EXTRA_SKIP.fullmatch(value) or SKIP_REVIEW.fullmatch(value) or SKIP.fullmatch(skip_value):
            return self.finish_name('', react)
        if UNCERTAIN.search(value) or UNSURE.search(value):
            return super().handle(text, react)
        if REASK_CONTEXT.search(value):
            return self.reask_name()
        if self.name_reasked and self.stage != 'confirm_name':
            candidate = extract_name(text, doll=self.setup == 1)
            if candidate:
                self.pending_name = candidate
                return self.ask('confirm_name', self.confirm_question())
        return super().handle(text, react)

    def review_model_name(self, original_text, model_name):
        """Optional boundary guard; current app does not invoke an LLM here.

        A proposed spelling absent from the utterance must be re-questioned.
        This does not validate ownership, and is not a model integration.
        """
        if self.stage not in ('child_name', 'doll_name', 'confirm_name'):
            raise ValueError('Name review is only valid during name setup')
        if not model_name or model_name not in original_text:
            return self.reask_name('Please say the name again.')
        return None
