"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
from time import monotonic
from ._mixed import CORRECTION_LEAD, DEPARTURE, MixedDialogue
from ._base import HELP, SWITCH, help_then_resume, mentions, name_command, normalize
WORD_HELP = re.compile('(?:아까\\s+)?([a-z]+)\\s*(?:가|이|는|은)?\\s*(?:뭐야|무슨\\s*뜻(?:이야)?)')
GLOSS = {'why': '‘왜’라는 뜻이야.', 'house': '‘집’이라는 뜻이야.', 'tower': '‘탑’이라는 뜻이야.', 'bridge': '‘다리’라는 뜻이야.'}
PLAY_OBJECTS = {'집': 'house', '탑': 'tower', '다리': 'bridge'}
INVITATION = re.compile("(?:우리\\s*)?(?:같이\\s*)?(?:큰\\s*)?(?P<ko>집|탑|다리|house|tower|bridge)(?:을|를)?\\s*(?:만들자|지어\\s*보자|쌓자)(?:[.!]\\s*(?:큰\\s*)?(?P<repeat>house|tower|bridge|집|탑|다리))?|let['’]s (?:make|build) (?:a|the) (?:big )?(?P<en>house|tower|bridge)")
ROOF = re.compile('(?:지붕|roof)(?:은|는|을)?\\s*(.+?)(?:으?로)\\s*(?:하자|할래)')
INTERJECTION = re.compile('^(?:앗|아차|어|아)[ ,!]+')
CONTINUE = re.compile('(?:(?:나는|난|나)\\s*)?(?:아직\\s*)?(?:더\\s*(?:할래|얘기할래|말할래)|계속\\s*(?:얘기하자|말할래))|i want to keep talking')

class ClosingReviewDialogue(MixedDialogue):
    rest_seconds = 20

    def __init__(self, clock=monotonic):
        super().__init__()
        self.clock = clock
        self.rest_until = 0
        self.play_object = None

    def rest(self, reply, *, play_object=None, **details):
        self.stage, self.question, self.retried = ('resting', '', False)
        self.play_object = play_object
        self.rest_until = self.clock() + self.rest_seconds
        return self.rest_reply(reply, **details)

    def rest_reply(self, reply, **details):
        return dict(self.result(reply, **details), rest_ms=max(0, round((self.rest_until - self.clock()) * 1000)))

    def finish(self, reaction, **details):
        return self.rest(reaction, **details)

    def retry(self, note):
        if self.retried:
            return self.result('천천히 말해도 돼.')
        return super().retry(note)

    def expire_rest(self):
        if self.stage == 'resting' and self.clock() >= self.rest_until:
            self.close()

    def handle(self, text, react):
        value = normalize(text)
        command = name_command(text, self.doll or 'dolly')
        self.expire_rest()
        if self.stage != 'idle':
            departure = INTERJECTION.sub('', value, count=1)
            if not value.endswith('?') and DEPARTURE.fullmatch(departure.rstrip('.!')):
                return self.close()
            last = re.split('[.!?。]+', value.rstrip('.!?。'))[-1].strip()
            if self.setup == 2 and CONTINUE.fullmatch(last):
                if self.stage == 'resting':
                    return self.rest('Sure! We can keep talking.', play_object=self.play_object)
                return self.result('Sure! We can keep talking.')
            word = WORD_HELP.fullmatch(value.rstrip('?!.'))
            if word:
                gloss = GLOSS.get(word[1])
                if not gloss and self.question:
                    explanation, _, complete = help_then_resume(self.question, f'{word[1]} 무슨 뜻')
                    if complete:
                        gloss = explanation
                gloss = gloss or '그 단어 뜻은 아직 잘 모르겠어.'
                if self.stage == 'resting':
                    return self.rest_reply(gloss)
                return self.result(gloss, self.question)
        if self.topic == 'play' and self.preferences.get('play') == 'blocks':
            invitation = INVITATION.fullmatch(value.rstrip('!.?'))
            if invitation:
                item = invitation['ko'] or invitation['en']
                play_object = PLAY_OBJECTS.get(item, item)
                repeated = invitation['repeat']
                if not repeated or PLAY_OBJECTS.get(repeated, repeated) == play_object:
                    return self.rest(f"Yeah! Let's make the {play_object}!", play_object=play_object)
        if self.stage == 'resting':
            if command == 'start':
                return self.begin()
            if command == 'stop':
                return self.close()
            if value.rstrip('.!?') in ('말하기 싫어', '잠깐 쉴래', 'i want a break'):
                return self.close('Okay.')
            if HELP.search(text):
                return self.rest_reply('어떤 말이 궁금해?')
            if SWITCH.search(text):
                return self.choose(self.topic)
            if CORRECTION_LEAD.match(value):
                item = self.correction(value)
                if item and item != self.preferences.get(self.topic):
                    self.item = self.preferences[self.topic] = item
                    return self.ask('reason', f'Why do you like {item}?')
            if self.play_object == 'house':
                roof = ROOF.fullmatch(value.rstrip('!.?'))
                if roof:
                    color = self.select_roof_color(roof[1])
                    if color:
                        return self.rest(f'A {color} roof!', play_object='house')
            return self.rest_reply("I'm listening.")
        return super().handle(text, react)

    @staticmethod
    def select_roof_color(value):
        hits = mentions('color', value)
        if len(hits) == 1 and hits[0][:2] == (0, len(value)):
            return hits[0][2]
        return None
