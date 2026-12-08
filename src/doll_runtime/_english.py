"""English-only policy shared by PC text, microphone and Orange Pi entry points."""
import re
from ._nickname import NicknameReviewDialogue
from ._base import ITEMS, mentions, normalize, name_command
from .calls import canonical_call
from .language import allowed, RETRY

YES = {"yes", "yeah", "yep", "yes please", "correct", "that's right", "i do"}
NO = {"no", "nope", "no thanks", "not really", "i don't", "i do not"}
NEGATIVE = re.compile(r"\b(?:no|not|don't|do not|dislike|hate|never)\b", re.I)
UNCERTAIN = re.compile(r"\b(?:maybe|might|perhaps|if|not sure|don't know|do not know)\b", re.I)
OTHER = re.compile(r"\bmy (?:friend|sister|brother|mom|dad|mother|father)\b", re.I)
POSITIVE = re.compile(r"\b(?:like|love|enjoy|prefer|favorite|favourite)\b", re.I)
HELP = re.compile(r"what does (?:the word )?['\"]?([a-z]+)['\"]? mean", re.I)
GLOSS = {
    "why": "Why asks for a reason.", "favorite": "Your favorite is the one you like best.",
    "still": "Still means you liked it before and you like it now.",
    "crunchy": "Crunchy food makes a little sound when you bite it.",
    "dislike": "Dislike means you do not like something.",
    "blue": "Blue is the color of a clear sky.", "color": "Blue, red and yellow are colors.",
    "food": "Food is something you eat.", "toys": "Toys are things you play with.",
    "light": "A light color is pale, like light blue.", "cheese": "Cheese is a food made from milk.",
    "house": "A house is a place where people live.", "tower": "A tower is a tall building.",
    "bridge": "A bridge helps you cross over water or a road.",
}

def clean(text):
    return normalize(text).replace("’", "'").strip(" .,!?")

def alias_hits(topic, text):
    return {item for _, _, item in mentions(topic, text)}

class EnglishDialogue(NicknameReviewDialogue):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pending_preference = None

    def result(self, *lines, **details):
        # Older inherited rules are retained for conversation transitions only.
        replacements = {
            "Then call me Dori! 그럼 나를 도리라고 불러 줘!": "Then call me Dori!",
            "천천히 말해도 돼.": "Take your time.",
            "좋아하는 색깔을 말해 줘. 파란색이나 노란색처럼!": "Which color do you like? Blue or yellow?",
            "좋아하는 음식을 말해 줘. 사과나 피자처럼!": "Which food do you like? Apples or pizza?",
            "좋아하는 장난감이나 놀이를 말해 줘. 블록이나 숨바꼭질처럼!": "Which game or toy do you like? Blocks or tag?",
        }
        return super().result(*(replacements.get(s, s) if allowed(replacements.get(s, s)) else RETRY
                                for s in lines if s), **details)

    def close(self, reaction='', **details):
        self.pending_preference = None
        return super().close(reaction, **details)

    def finish_name(self, name, react):
        result = super().finish_name(name, react)
        if self.doll == '\ub3c4\ub9ac':
            self.doll = 'Dori'
            result['doll'] = 'Dori'
        return result

    def meaning(self, text):
        key = clean(text)
        m = HELP.fullmatch(key)
        if m and m[1] not in {'that', 'this', 'it'}:
            explanation = GLOSS.get(m[1], "I don't know that word yet. Can you try another word?")
        elif self.pending_preference:
            sign, item = self.pending_preference
            explanation = (f"Tell me if you {sign} {item}." if item else
                           f"Tell me the thing you {sign}.")
        elif self.stage in {'child_name', 'doll_name', 'confirm_name'}:
            explanation = ("Tell me what to call you." if self.setup == 0 else
                           "Choose a name for me.")
        elif self.stage in {'pick', 'new_pick'}:
            explanation = "Tell me one thing you like best."
        elif self.stage == 'still':
            explanation = f"Do you like {self.item} now?"
        elif 'reason' in self.stage:
            explanation = "Tell me why. You can say just a few words."
        else:
            explanation = "You can answer with a few English words."
        if self.pending_preference:
            return self.result(explanation, *self.clarify(*self.pending_preference)['lines'])
        return self.result(explanation, self.question)

    def select_item(self, text):
        value = clean(text)
        if UNCERTAIN.search(value) or OTHER.search(value):
            return None
        prefer = re.fullmatch(r"i prefer (.+?) (?:to|over) (.+)", value)
        if prefer:
            value = prefer[1]
        elif 'instead of' in value:
            value = value.split('instead of', 1)[0]
        elif re.search(r"\b(?:actually|instead)\b", value):
            value = re.split(r"\b(?:actually|instead)\b", value)[-1].strip(' ,')
        elif 'but' in value:
            before, after = re.split(r'\bbut\b', value, maxsplit=1)
            if NEGATIVE.search(before) and POSITIVE.search(after):
                value = after
        if NEGATIVE.search(value):
            return None
        found = alias_hits(self.topic, value)
        return next(iter(found)) if len(found) == 1 else None

    def item_polarity(self, text):
        key = clean(text)
        if UNCERTAIN.search(key) or OTHER.search(key):
            return None
        if key in YES:
            return True
        if key in NO:
            return False
        targets = alias_hits(self.topic, key)
        if targets and self.item not in targets:
            return None
        if self.item in targets:
            if len(targets) > 1:
                return super().item_polarity(text)
            if NEGATIVE.search(key):
                return False
            if POSITIVE.search(key) or key in {clean(x) for row in ITEMS[self.topic] if row[0] == self.item
                                                for x in (row[0], *row[2])}:
                return True
        return super().item_polarity(text)

    def clarify(self, sign, item=None):
        self.pending_preference = (sign, item)
        question = (f"Do you mean you {sign} {item}?" if item else
                    "What don't you like?" if sign == 'dislike' else
                    "What do you like?" if sign == 'like' else "What do you like or dislike?")
        return self.result(question)

    def handle(self, text, react):
        self.expire_rest()
        if not allowed(text):
            return self.result() if self.stage in {'idle', 'resting'} else self.result(RETRY)
        text = text.strip()
        key = clean(text)
        command = name_command(canonical_call(text, self.doll, self.setup, self.stage), self.doll or 'dolly')
        if command or (self.stage != 'idle' and key in {'bye', 'goodbye', 'i have to go', 'i need to go', 'i want a break'}):
            self.pending_preference = None
            if command == 'start':
                return self.begin() if self.stage in {'idle', 'resting'} else self.result(self.question)
            return self.close()
        if self.stage == 'idle':
            return self.result()
        if key in {'change topic', 'change the topic', 'talk about something else'}:
            self.pending_preference = None
            return self.choose(self.topic)
        if HELP.fullmatch(key) or key in {'what does that mean', 'what does this mean', 'what does it mean', 'i do not understand', "i don't understand"}:
            return self.meaning(text)
        if key in {'again', 'again please', 'repeat please', 'say it again'}:
            if self.pending_preference:
                return self.clarify(*self.pending_preference)
            return self.result(self.question or "I'm listening.")
        if self.pending_preference:
            sign, item = self.pending_preference
            if key in NO and item:
                return self.clarify(sign)
            targets = alias_hits(self.topic, text)
            if UNCERTAIN.search(key):
                self.pending_preference = None
                return self.result("That's okay.", self.question)
            if key in YES and item and sign != 'like or dislike':
                self.pending_preference = None
                if sign == 'like':
                    return self.handle(item, react)
                if self.preferences.get(self.topic) == item:
                    self.preferences.pop(self.topic)
                    self.item = item
                    return self.ask('old_no_reason', f"Why don't you like {item} anymore?")
                return self.result(f"You dislike {item}.", self.question)
            if len(targets) == 1:
                target = self.select_item(text) or next(iter(targets))
                if NEGATIVE.search(key):
                    sign = 'dislike'
                elif POSITIVE.search(key):
                    sign = 'like'
                return self.clarify(sign, target)
            if item and key in {'like', 'dislike'}:
                return self.clarify(key, item)
            return self.result('Could you say yes or no?' if item else 'Which thing do you mean?')
        if self.stage in {'pick', 'new_pick', 'reason', 'still', 'new_reason'}:
            fragments = {"i like": 'like', 'like': 'like', "i don't like": 'dislike',
                         'i do not like': 'dislike', 'not like': 'dislike', 'it like': 'like or dislike'}
            if key in fragments:
                # An incomplete statement does not authorize deleting a remembered preference.
                return self.clarify(fragments[key])
        if self.stage in {'pick', 'new_pick'}:
            if OTHER.search(key) or UNCERTAIN.search(key):
                return self.result("Tell me one thing you like, when you're ready.", self.question)
            targets = alias_hits(self.topic, text)
            if len(targets) == 1 and NEGATIVE.search(key) and not self.select_item(text):
                return self.result(f"You don't like {next(iter(targets))}.", self.question)
            if len(targets) > 1 and not self.select_item(text):
                return self.result('Which one do you like best?', self.question)
        # Every single name candidate is confirmed before it is stored.
        if self.stage in {'child_name', 'doll_name'}:
            from ._base import extract_name
            name = extract_name(text, doll=self.setup == 1)
            if name and clean(name) not in {'like', 'dislike', 'maybe', 'nothing'}:
                self.pending_name = name
                return self.ask('confirm_name', self.confirm_question())
        if self.stage == 'confirm_name':
            if key in YES:
                return self.finish_name(self.pending_name, react)
            if key in NO:
                return self.reask_name()
        return super().handle(text, react)
