"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from ._confirmation import ConfirmingDialogue
from ._base import HELP, NO, SWITCH, UNKNOWN, YES, mentions, name_command, normalize, selection
MAYBE = re.compile('\\b(?:maybe|might|perhaps|if)\\b|(?:좋을|일)\\s*수도|고민\\s*중|아직\\s*안\\s*정|라면|으면|면\\s*좋')
CONTRAST = re.compile('하지만|그런데|\\bbut\\b|\\bthough\\b|[,;]')
CHANGE = re.compile('말고|대신|\\binstead\\b|\\bactually\\b|^아니[, ]')
CORRECTION_LEAD = re.compile('^(?:아[, ]+)?(?:아니(?:야)?|actually|no)[,!.\\s]+')
SELF_CLAUSE = re.compile('^(?:(?:나는|난|내가|저는)\\s+|i\\s+)')
OTHER_PERSON = re.compile('(?:언니|누나|오빠|형|동생|엄마|아빠|친구)(?:가|는|은|도|이|의|\\s|$)|\\bmy (?:sister|brother|mom|dad|friend)\\b')
DEPARTURE = re.compile('(?:나\\s*)?(?:이제\\s*)?(?:갈래|가야\\s*돼|갈게|그만\\s*할래|안\\s*할래)|(?:잠깐\\s*)?(?:나\\s*)?(?:쉬|화장실)\\s*(?:하러\\s*|에\\s*)?(?:갈래|갈게|갔다\\s*올게)|(?:엄마|아빠)(?:가)?\\s*(?:부른다|불러서|불러)\\s*(?:나\\s*)?(?:이제\\s*)?(?:갈래|갈게|가야\\s*돼)|i (?:have|need|got) to go(?: now)?')
PICK_HELP = {'color': '좋아하는 색깔을 말해 줘. 파란색이나 노란색처럼!', 'food': '좋아하는 음식을 말해 줘. 사과나 피자처럼!', 'play': '좋아하는 장난감이나 놀이를 말해 줘. 블록이나 숨바꼭질처럼!'}
EXPLICIT_NO = re.compile('^not\\b|\\b(?:i hate|i do not like|i don[\\x27\\u2019]t really like)\\b|(?:^|\\s)안\\s*좋|좋아하지\\s*않')
EXPLICIT_YES = re.compile('\\bi (?:love|enjoy)\\b|\\b(?:love|enjoy) it\\b|마음에\\s*들')

class MixedDialogue(ConfirmingDialogue):

    def correction(self, value):
        lead = CORRECTION_LEAD.match(value)
        clauses = [c.strip() for c in re.split('[.!?,]+|\\bbut\\b|근데|그런데', value[lead.end():] if lead else value) if c.strip()]
        own = [c for c in clauses if SELF_CLAUSE.match(c) and (not OTHER_PERSON.search(c))]
        if OTHER_PERSON.search(value):
            return self.select_item(own[0]) if len(own) == 1 else None
        if lead and len(clauses) == 1:
            return self.select_item(clauses[0])
        if CHANGE.search(value):
            return self.select_item(value)
        return None

    def select_item(self, text):
        value = normalize(text)
        if MAYBE.search(value):
            return None
        korean = re.fullmatch('(.+?)보다\\s*(.+)', value)
        english = re.fullmatch('i prefer\\s+(.+?)\\s+(?:to|over)\\s+(.+?)[.!?]*', value)
        if korean and YES.search(korean[2]) and mentions(self.topic, korean[1]):
            return selection(self.topic, korean[2])
        if english and mentions(self.topic, english[2]):
            return selection(self.topic, english[1])
        contrast = re.split('하지만|그런데|\\bbut\\b', value, maxsplit=1)
        if len(contrast) == 2 and EXPLICIT_NO.search(contrast[0]) and YES.search(contrast[1]):
            value = contrast[1]
        if EXPLICIT_NO.search(value):
            return None
        return selection(self.topic, value)

    def item_polarity(self, text):
        clauses = [c.strip() for c in CONTRAST.split(normalize(text))]
        targeted = [c for c in clauses if any((hit[2] == self.item for hit in mentions(self.topic, c)))]
        if any((UNKNOWN.search(c) or MAYBE.search(c) for c in targeted)):
            return None
        if targeted:
            decisions = set()
            for clause in targeted:
                named_negative = any((item == self.item and re.search('\\bnot\\s+(?:the\\s+)?$', clause[:start]) for start, _, item in mentions(self.topic, clause)))
                if named_negative or NO.search(clause) or EXPLICIT_NO.search(clause):
                    decisions.add(False)
                elif YES.search(clause) or EXPLICIT_YES.search(clause):
                    decisions.add(True)
            if decisions:
                return decisions.pop() if len(decisions) == 1 else None
        elif any((mentions(self.topic, c) for c in clauses)):
            return None
        elif any((UNKNOWN.search(c) or MAYBE.search(c) for c in clauses)):
            return None
        elif any((EXPLICIT_YES.search(c) for c in clauses)) and (not any((NO.search(c) for c in clauses))):
            return True
        return super().item_polarity(text)

    def handle(self, text, react):
        value = normalize(text)
        doll = self.doll or 'dolly'
        if self.stage == 'idle' or HELP.search(text) or name_command(text, doll):
            return super().handle(text, react)
        clauses = [part.strip() for part in re.split('[.!?。]+', value) if part.strip()]
        if clauses:
            last = clauses[-1]
            departure = DEPARTURE.match(last)
            if name_command(last, doll) == 'stop' or (departure and (departure.end() == len(last) or name_command(last[departure.end():].lstrip(' ,'), doll) == 'stop')):
                return self.close()
        if self.stage in ('pick', 'new_pick') and (not SWITCH.search(text)) and (not self.select_item(text)):
            if not (mentions(self.topic, value) or UNKNOWN.search(value) or MAYBE.search(value)):
                return self.result(PICK_HELP[self.topic], self.question)
        if self.stage in ('reason', 'new_reason', 'related', 'still', 'far'):
            previous = self.preferences.get(self.topic)
            item = self.correction(value)
            correcting_reason = self.stage in ('reason', 'new_reason')
            if item and item != previous and (correcting_reason or (CORRECTION_LEAD.match(value) and item != self.item and YES.search(value))):
                self.item = self.preferences[self.topic] = item
                stage = self.stage if correcting_reason else 'reason'
                return self.ask(stage, f'Why do you like {item}?')
        return super().handle(text, react)
