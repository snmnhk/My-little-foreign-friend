"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._closing import ClosingReviewDialogue
from ._base import HELP, extract_name, name_command, normalize
TOKEN = "([가-힣]{1,12}?|[A-Za-z][A-Za-z'-]{0,23})"
UNCERTAIN = re.compile('아직|생각\\s*중|다시\\s*생각할게|고민|일\\s*수도|할\\s*수도|못\\s*골|모르|not sure|might|maybe|haven.t decided', re.I)
RETRACT = re.compile('^(?:방금\\s*)?(?:말한|지어\\s*준|그)\\s*이름(?:은|을)?\\s*(?:장난이었어|취소할게|취소할래)$|^(?:취소(?:할게|야)?|cancel)$', re.I)
SKIP_REVIEW = re.compile("^(?:이름\\s*알려\\s*주는\\s*건\\s*싫으니까\\s*넘어가자|이번(?:에는|엔)\\s*(?:네\\s*)?이름\\s*정하는\\s*질문은\\s*패스할래|호칭은\\s*이따\\s*알려\\s*줄게,\\s*지금은\\s*다음\\s*거\\s*하자|오늘은\\s*너\\s*이름\\s*없이\\s*놀고\\s*싶어|됐어,\\s*건너뛰자|i don['’]t want to share my name|(?:내\\s*)?이름(?:은|을)?\\s*(?:말|알려)\\s*(?:하기|주기)\\s*싫어(?:요)?)$", re.I)

def explicit_name(text, stage):
    value = text.strip().rstrip('.!?。').strip()
    if UNCERTAIN.search(value) or '=' in value or re.search('출력|화면|따라\\s*말|라고\\s*했어|하래|불러도\\s*되냐', value):
        return None
    if stage == 'child_name':
        patterns = ['(?:^|이고\\s+)나는\\s+' + TOKEN + '(?:이야|야)$', '^(?:여기서는\\s*)?(?:나를|저를)\\s+' + TOKEN + '(?:이라고|라고)\\s*불러\\s*줘$', '^\\S+\\s+아니고\\s+' + TOKEN + '(?:이라고|라고)\\s*불러$', '(?:^|;\\s*)(?:please\\s+)?call me\\s+' + TOKEN + '$', '^(?:엄마|아빠)가\\s*부르는\\s*내\\s*별명은\\s*' + TOKEN + '(?:이야|야)$', '^별명으로는\\s*' + TOKEN + '(?:이라고|라고)\\s*불러\\s*주면\\s*좋겠어$', '^not\\s+\\S+\\.\\s*call me\\s+' + TOKEN + ',\\s*please$']
    else:
        patterns = ['(?:^|이고\\s+)너는\\s+' + TOKEN + '(?:으)?로\\s*부를게$', '^\\S+\\s+말고\\s+' + TOKEN + '(?:이라고|라고)\\s*정할게$', '^your nickname will be\\s+' + TOKEN + '$', '(?:^|이고\\s+)너는\\s+' + TOKEN + '(?:으)?로\\s*정했어$', '^i changed my mind:\\s*' + TOKEN + ',\\s*not\\s+\\S+$', '^네\\s*이름은\\s*' + TOKEN + '(?:으)?로\\s*할래\\.\\s*그걸로\\s*정했어$']
    for pattern in patterns:
        m = re.search(pattern, value, re.I)
        if m:
            candidate = m[1]
            if extract_name(candidate) == candidate:
                return candidate
    return None

class NameReviewDialogue(ClosingReviewDialogue):

    def handle(self, text, react):
        if self.stage not in ('child_name', 'doll_name', 'confirm_name'):
            return super().handle(text, react)
        value = normalize(text).rstrip('.!?。')
        if name_command(text, self.doll or 'dolly') or HELP.search(text):
            return super().handle(text, react)
        if RETRACT.fullmatch(value):
            self.pending_name = ''
            return self.ask(('child_name', 'doll_name')[self.setup], self.name_question(), 'Okay.')
        if SKIP_REVIEW.fullmatch(value):
            return self.finish_name('', react)
        current = ('child_name', 'doll_name')[self.setup]
        if self.stage == 'confirm_name':
            negative = re.match('^(?:아니(?:야|요)?|no)\\b[ ,]*', value, re.I)
            conflict = re.fullmatch('(?:응|네|yes)[ ,]+(?:그런데\\s*)?(?:아니(?:야)?|no)\\s*(?:잠깐|wait)?', value, re.I)
            other = re.fullmatch("그건\\s*(?:내\\s*)?(?:친구|동생|언니|누나|형|오빠)\\s*이름이야|that is my (?:sister|brother|friend)['’]s name", value, re.I)
            if negative or conflict or other:
                replacement = None
                if negative:
                    tail = text.strip().rstrip('.!?。')[negative.end():].strip()
                    if current == 'child_name':
                        m = re.fullmatch(TOKEN + '(?:이야|야)', tail, re.I)
                        replacement = m[1] if m else explicit_name(tail, current)
                    else:
                        replacement = explicit_name(tail, current)
                    if replacement and extract_name(replacement) != replacement:
                        replacement = None
                self.pending_name = replacement or ''
                if replacement:
                    return self.ask('confirm_name', self.confirm_question())
                return self.ask(current, self.name_question(), 'Okay.')
        found = explicit_name(text, current)
        if found:
            self.pending_name = found
            return self.ask('confirm_name', self.confirm_question())
        if self.stage == 'confirm_name' and UNCERTAIN.search(value):
            self.pending_name = ''
            return self.ask(current, self.name_question(), 'Okay.')
        return super().handle(text, react)
