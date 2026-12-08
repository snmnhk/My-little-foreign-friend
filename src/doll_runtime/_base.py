"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
from dataclasses import dataclass, field
import re
import unicodedata
from ._meaning import help_then_resume
TOPICS = {'food': ('Food', 'Food', 'What food do you like?'), 'play': ('Games and toys', 'Games and toys', 'What games or toys do you like?'), 'color': ('Colors', 'Colors', "What's your favorite color?")}
TOPIC_ALIASES = {'food': ('food',), 'play': ('games and toys', 'games', 'toys'), 'color': ('color', 'colors')}
ITEMS = {'food': [('pizza', 'pizza', (), 'cheese bread', 'seaweed soup'), ('cheese bread', 'cheese bread', (), 'pizza', 'seaweed soup'), ('seaweed soup', 'seaweed soup', (), 'soup', 'pizza'), ('soup', 'soup', (), 'seaweed soup', 'pizza'), ('apples', 'apples', ('apple',), 'pears', 'seaweed soup'), ('pears', 'pears', ('pear',), 'apples', 'pizza'), ('rice balls', 'rice balls', ('rice ball',), 'rice', 'apples'), ('rice', 'rice', (), 'rice balls', 'pears'), ('eggs', 'eggs', ('egg',), 'omelets', 'pears'), ('omelets', 'omelets', ('omelet',), 'eggs', 'apples'), ('tteokbokki', 'tteokbokki', (), 'rice cakes', 'apples'), ('rice cakes', 'rice cakes', ('rice cake',), 'tteokbokki', 'apples'), ('yogurt', 'yogurt', ('yoghurt',), 'cheese', 'rice'), ('cheese', 'cheese', (), 'yogurt', 'rice'), ('ice cream', 'ice cream', ('icecream',), 'yogurt', 'rice'), ('strawberry ice cream', 'strawberry ice cream', (), 'ice cream', 'rice'), ('korean melon', 'korean melon', ('korean melon',), 'melon', 'omelets'), ('melon', 'melon', (), 'korean melon', 'rice')], 'play': [('toy cars', 'toy cars', ('toy car',), 'toy trucks', 'puzzles'), ('toy trucks', 'toy trucks', ('toy truck',), 'toy cars', 'puzzles'), ('puzzles', 'puzzles', ('puzzle',), 'blocks', 'toy cars'), ('blocks', 'blocks', (), 'puzzles', 'tag'), ('tag', 'tag', (), 'hide-and-seek', 'blocks'), ('hide-and-seek', 'hide-and-seek', ('hide and seek',), 'tag', 'toy cars'), ('toy trains', 'toy trains', ('toy train',), 'toy cars', 'puzzles'), ('shadow play', 'shadow play', ('shadow games',), 'shadow puppets', 'toy trains'), ('shadow puppets', 'shadow puppets', ('shadow puppet',), 'shadow play', 'tag'), ('pretend shop', 'pretend shop', ('pretend store',), 'toy kitchen', 'puzzles'), ('toy kitchen', 'toy kitchen', (), 'pretend shop', 'tag')], 'color': [('red', 'red', (), 'orange', 'yellow'), ('orange', 'orange', (), 'yellow', 'green'), ('yellow', 'yellow', (), 'green', 'blue'), ('green', 'green', (), 'blue', 'purple'), ('blue', 'blue', (), 'purple', 'pink'), ('purple', 'purple', (), 'pink', 'brown'), ('pink', 'pink', (), 'brown', 'black'), ('brown', 'brown', (), 'black', 'white'), ('black', 'black', (), 'white', 'gray'), ('white', 'white', (), 'gray', 'gold'), ('gray', 'gray', ('grey',), 'gold', 'silver'), ('gold', 'gold', (), 'silver', 'red'), ('silver', 'silver', (), 'red', 'orange')]}
ITEM_INDEX = {row[0]: row for rows in ITEMS.values() for row in rows}
HELP = re.compile('무슨\\s*(?:뜻|말)|이해가\\s*안|못\\s*알아듣|what does .+ mean', re.I)
SWITCH = re.compile('다른\\s*(?:얘기|이야기|주제)|change (?:the )?topic|talk about something else', re.I)
UNKNOWN = re.compile('아직.*(?:몰라|모르|안\\s*골|못\\s*골)|모르겠|몰라|미정|not sure|don.t know|haven.t (?:picked|chosen)', re.I)
NO = re.compile('\\b(?:no|nope|don.t like|dislike|not anymore|not really)\\b|아니|싫|별로|안\\s*좋|좋아하지\\s*않', re.I)
YES = re.compile('\\b(?:yes|yeah|yep|i like|i do|i still do)\\b|^(?:응|네|예)(?:$|\\s|[,!.])|좋아', re.I)

def normalize(text):
    return re.sub('\\s+', ' ', unicodedata.normalize('NFKC', text).casefold()).strip()
NAME_PREFIX = re.compile("^(?:(?:제|내|저의|나의|인형의?|네|너의)\\s*이름(?:은|이)?|이름은)\\s*[:：]?\\s*|^(?:저는|나는|난|전)(?:\\s*[:,：]\\s*|\\s+)|^(?:my name is|i am|i['’]m|call (?:me|you)|your name is|(?:i['’]ll|let['’]s) call you)\\s+", re.I)
NAME_SUFFIX = re.compile('(?:이라고|라고)\\s*(?:불러\\s*줘|불러\\s*주세요|할래)|(?:으)?로\\s*(?:할래|할게|정할래)|이야|이에요|이예요|예요|입니다|야|(?:이라고|라고)\\s*해(?:요)?')
NON_NAMES = re.compile('^(?:안녕(?:하세요)?|몰라|모르겠어|싫어|좋아|아니(?:요)?|응|네|맞아|아직|그냥|이름|질문|뭐|무엇|하고|근데|사실|없어|말해|말하기|할래|있어|아무거나|감사합니다|고마워(?:요)?|모르겠어요|몰라요|괜찮아요|어때(?:요)?|어떨까(?:요)?|좋은데(?:요)?|비밀(?:이야|이에요)?|학생|어린이|사람|선생님|친구|hi|hello|yes|no|okay|skip|thanks|goodbye|none|unknown)$', re.I)
DOLL_PROPOSAL_PREFIX = re.compile('^(?:(?:how|what) about|너는|넌)\\s+', re.I)
DOLL_PROPOSAL_SUFFIX = re.compile('(?:(?:은|는)\\s*|\\s+)(?:어때(?:요)?|어떨까(?:요)?)$|(?:이라고|라고)\\s*(?:했으면|불렀으면)\\s*좋겠(?:어(?:요)?|다)$')
DOLL_NAME_FORMS = (('dolly',), ('bobo',), ('dori',))

def extract_name(text, *, doll=False):
    """Accept a short name or a supported introduction, preserving its spelling."""
    value = unicodedata.normalize('NFKC', text).strip().rstrip('.!?。').strip()
    if NON_NAMES.fullmatch(value):
        return None
    if doll:
        value = DOLL_PROPOSAL_PREFIX.sub('', value)
        value = DOLL_PROPOSAL_SUFFIX.sub('', value).strip()
    prefix = NAME_PREFIX.match(value)
    if prefix:
        value = value[prefix.end():].strip()
    suffix = re.search('(?:' + NAME_SUFFIX.pattern + ')$', value)
    if suffix and (prefix or suffix[0] != '야'):
        value = value[:suffix.start()].strip()
    elif prefix and re.fullmatch('[가-힣]{1,12}에요', value):
        value = value[:-2]
    if len(value) >= 2 and (value[0], value[-1]) in {('"', '"'), ("'", "'"), ('“', '”'), ('‘', '’')}:
        value = value[1:-1].strip()
    if not 0 < len(value) <= 24 or NON_NAMES.fullmatch(value):
        return None
    if re.fullmatch('[가-힣]{1,12}', value):
        return value
    if re.fullmatch("[A-Za-z]+(?:['-][A-Za-z]+)*(?: [A-Z][a-z]+(?:['-][A-Za-z]+)*){0,2}", value):
        if not any((NON_NAMES.fullmatch(part) for part in value.split())):
            return value
    return None

def name_command(text, name):
    key = normalize(name)
    names = next((forms for forms in DOLL_NAME_FORMS if key in forms), (key,))
    for value in names:
        label = re.escape(normalize(value))
        call = f'{label}(?:아|야)?'
        starts = 'hi|hello|안녕(?:하세요)?|얘기하자|이야기하자'
        stops = 'goodbye|bye|갈게|잘\\s*가|(?:이제\\s*)?그만(?:할래|\\s*(?:얘기|이야기)할래)?|대화\\s*끝내자'
        for kind, words in (('start', starts), ('stop', stops)):
            if re.fullmatch(f'(?:{call}[\\s,]+(?:{words})|(?:{words})[\\s,]+{call})[.!?~]*', normalize(text)):
                return kind
    return None

def mentions(topic, text):
    value = normalize(text)
    hits = []
    for item, gloss, aliases, _, _ in ITEMS[topic]:
        for alias in (item, gloss, *aliases):
            for match in re.finditer(f'(?<!\\w){re.escape(alias)}' + ('(?![a-z])' if alias.isascii() else ''), value):
                hits.append((match.start(), match.end(), item))
    hits.sort(key=lambda hit: (-(hit[1] - hit[0]), hit[0]))
    accepted = []
    for start, end, item in hits:
        if all((end <= a or start >= b for a, b, _ in accepted)):
            accepted.append((start, end, item))
    return sorted(accepted)

def selection(topic, text):
    text = normalize(text)
    clauses = re.split('말고|대신|instead[:,]?|(?:,|\\.)\\s*(?:아니|actually)(?=\\s|,|$)', text)
    if len(clauses) > 1:
        text = clauses[-1].lstrip(' ,')
    else:
        contrast = re.split('하지만|그런데|\\bbut\\b', text, maxsplit=1)
        if len(contrast) == 2 and NO.search(contrast[0]) and YES.search(contrast[1]):
            text = contrast[1]
    found = {item for _, _, item in mentions(topic, text)}
    if len(found) == 1 and (not NO.search(text)) and (not UNKNOWN.search(text)):
        return found.pop()
    return None

def polarity(topic, item, text):
    clauses = re.split('하지만|그런데|\\bbut\\b|[,;]', normalize(text))
    targeted = [c for c in clauses if any((hit[2] == item for hit in mentions(topic, c)))]
    if any((UNKNOWN.search(c) for c in targeted)):
        return None
    relevant = targeted or [c for c in clauses if not mentions(topic, c)]
    decisions = set()
    for clause in relevant:
        if UNKNOWN.search(clause):
            continue
        if NO.search(clause):
            decisions.add(False)
        elif YES.search(clause):
            decisions.add(True)
    if not decisions and targeted:
        lead = clauses[0].strip()
        if re.fullmatch('no|nope|아니|아니요', lead):
            return False
        if re.fullmatch('yes|yeah|응|네|예', lead):
            return True
    return decisions.pop() if len(decisions) == 1 else None

@dataclass
class Dialogue:
    child: str = ''
    doll: str = ''
    setup: int = 0
    preferences: dict = field(default_factory=dict)
    stage: str = 'idle'
    topic: str | None = None
    excluded: str | None = None
    item: str = ''
    question: str = ''
    retried: bool = False
    next_topic: int = 0

    def result(self, *lines, reaction_source=None, raw=None):
        return dict(lines=[line for line in lines if line], stage=self.stage, topic=self.topic, doll=self.doll or 'dolly', reaction_source=reaction_source, model_draft=raw)

    def ask(self, stage, question, prefix='', **details):
        self.stage, self.question, self.retried = (stage, question, False)
        return self.result(prefix, question, **details)

    def close(self, reaction='', **details):
        self.stage, self.question, self.topic, self.excluded = ('idle', '', None, None)
        return self.result(reaction, 'Goodbye!', **details)

    def finish(self, reaction, **details):
        return self.close(reaction, **details)

    def choose(self, excluded=None, prefix=''):
        self.excluded = excluded
        choices = [label for key, (label, _, _) in TOPICS.items() if key != excluded]
        return self.ask('choose', 'Which topic? ' + ' / '.join(choices), prefix)

    def retry(self, note):
        if self.retried:
            return self.close('We can talk next time.')
        self.retried = True
        return self.result(note, self.question)

    def begin(self):
        if self.setup == 0:
            return self.ask('child_name', "Hi! What's your name?")
        if self.setup == 1:
            return self.ask('doll_name', 'What name would you give me?')
        return self.start_next_topic()

    def start_topic(self, key, prefix=''):
        self.topic, self.excluded = (key, None)
        self.item = self.preferences.get(key, '')
        if self.item:
            return self.ask('still', f'Do you still like {self.item}?', prefix)
        return self.ask('pick', TOPICS[key][2], prefix)

    def start_next_topic(self, prefix=''):
        topics = ('color', 'food', 'play')
        key = topics[self.next_topic]
        self.next_topic = (self.next_topic + 1) % len(topics)
        return self.start_topic(key, prefix)

    def meaning(self, text):
        item = ITEM_INDEX.get(self.item)
        if self.stage == 'choose' and (not re.search('[a-z]', text, re.I)):
            labels = [label for key, (_, label, _) in TOPICS.items() if key != self.excluded]
            return self.result(' / '.join(labels) + ' 중에서 고르라는 뜻이야.', self.question)
        anchor = self.question.removeprefix('Hi! ')
        explanation, _, complete = help_then_resume(anchor, text)
        question = self.question
        if item and (not complete) and (not re.search('[a-z]', text, re.I)):
            label = item[1]
            if self.stage in ('reason', 'far_reason', 'new_reason'):
                explanation = f"'{label}'을(를) 왜 좋아하는지 물었어."
            elif self.stage in ('related_no_reason', 'old_no_reason'):
                explanation = f"'{label}'을(를) 왜 싫어하는지 물었어."
            elif self.stage in ('related', 'far'):
                explanation = f"'{label}'도 좋아하는지 물었어."
            elif self.stage == 'still':
                explanation = f"아직도 '{label}'을(를) 좋아하는지 물었어."
        return self.result(explanation, question)

    def compare(self, kind, prefix='', **details):
        self.item = ITEM_INDEX[self.item][3 if kind == 'related' else 4]
        return self.ask(kind, f'Do you like {self.item} too?', prefix, **details)

    def select_item(self, text):
        return selection(self.topic, text)

    def item_polarity(self, text):
        return polarity(self.topic, self.item, text)

    def handle(self, text, react):
        command = name_command(text, self.doll or 'dolly')
        if self.stage == 'idle':
            if command == 'start':
                return self.begin()
            return self.result(f"Say Hi, {self.doll or 'dolly'} to start.")
        if command == 'stop':
            return self.close()
        if command == 'start':
            return self.result(self.question)
        if HELP.search(text):
            return self.meaning(text)
        if re.fullmatch('(?i)(?:말하기 싫어|잠깐 쉴래|i want a break)[.!?]*', text):
            return self.close('Okay.')
        if self.setup == 2 and SWITCH.search(text):
            return self.choose(self.topic or self.excluded)
        if self.stage in ('child_name', 'doll_name'):
            skip = normalize(text).rstrip('.!?') in ('skip', '건너뛸래', '건너뛰기')
            name = '' if skip else extract_name(text, doll=self.stage == 'doll_name')
            if not skip and name is None:
                return self.result('Please say just the name.', self.question)
            if self.stage == 'child_name':
                self.child = '' if skip else name
                self.setup = 1
                return self.ask('doll_name', 'What name would you give me?', f'Nice to meet you, {name}!' if name and (not skip) else 'Nice to meet you!')
            self.doll = '' if skip else name
            self.setup = 2
            return self.start_next_topic(prefix=f'{name}! Thank you.' if not skip else 'Okay!')
        if self.stage == 'choose':
            text_key = normalize(text).rstrip('.!?')
            text_key = re.sub('(?:\\s*(?:얘기|이야기)\\s*(?:할래|하자)|\\s*(?:으로|로)\\s*할래)$', '', text_key).strip()
            text_key = re.sub('^(?:let.s talk about|i want to talk about)\\s+', '', text_key)
            key = next((k for k, names in TOPIC_ALIASES.items() if text_key in names), None)
            if not key or key == self.excluded:
                return self.result(self.question)
            return self.start_topic(key)
        if self.stage in ('pick', 'new_pick'):
            item = self.select_item(text)
            if not item:
                return self.retry('Try one item from the demo examples.')
            self.item = self.preferences[self.topic] = item
            return self.ask('reason' if self.stage == 'pick' else 'new_reason', f'Why do you like {item}?')
        if self.stage in ('related', 'still', 'far'):
            answer = self.item_polarity(text)
            if answer is None:
                return self.retry('Can you say yes or no?')
            if self.stage == 'still':
                if answer:
                    return self.compare('far')
                self.preferences.pop(self.topic, None)
                return self.ask('old_no_reason', f"Why don't you like {self.item} anymore?")
            if self.stage == 'far':
                return self.ask('far_reason', f'Why do you like {self.item}?') if answer else self.finish('I see.')
            return self.finish('Nice!') if answer else self.ask('related_no_reason', f"Why don't you like {self.item}?")
        if UNKNOWN.search(text):
            return self.retry('Take your time.')
        reaction, source, draft = react(self.question, text)
        details = dict(reaction_source=source, raw=draft)
        if self.stage == 'reason':
            return self.compare('related', reaction, **details)
        if self.stage == 'old_no_reason':
            return self.ask('new_pick', 'What do you like now?', reaction, **details)
        return self.finish(reaction, **details)
