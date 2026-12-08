"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._reask import ReaskDialogue
from ._base import normalize
SKIP_VARIANTS = re.compile('(?:(?:그냥|또|이번엔)\\s+)?넘어가자|(?:(?:또|그냥|이번엔)\\s+)?건너뛸래|다음\\s+질문으로\\s+가자|(?:please\\s+skip|skip[, ]+please)', re.I)
KEEP_NAMING = re.compile("건너뛰지\\s*마(?:세요)?|넘어가지\\s*마(?:세요)?|(?:please\\s+)?don['’]t\\s+skip(?:[, ]+please)?", re.I)

POLITE_SKIP = re.compile('(?:(?:그냥|또|이번엔)\\s+)?(?:다음\\s+질문으로\\s+)?(?:넘어가\\s*주세요|넘어가\\s*주실래요|넘어갈래요)|(?:(?:그냥|또|이번엔)\\s+)?건너뛰어\\s*주세요', re.I)

class SkipReviewDialogue(ReaskDialogue):

    def handle(self, text, react):
        if self.stage in ('child_name', 'doll_name', 'confirm_name'):
            value = normalize(text).rstrip('.!?。').strip()
            if SKIP_VARIANTS.fullmatch(value) or POLITE_SKIP.fullmatch(value):
                return self.finish_name('', react)
            if KEEP_NAMING.fullmatch(value):
                return self.result('Okay.', self.question)
        return super().handle(text, react)
