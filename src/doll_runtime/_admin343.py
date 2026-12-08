"""Two-step demo reset; Yes is authorized only in the reset confirmation context."""
import copy
import re
from ._session326 import SessionDialogue
from ._english import clean
from .language import allowed
from meaning326 import help_intent, translate_line

RESET_QUESTION = "정말 리셋하시겠습니까?"
RESET_DONE = "The demo is reset. Say 'Hi' to start."
RESET_CANCEL = "Okay. I won't reset."
RESET_TIMEOUT = "Reset canceled."
RESET_MEANINGS = {
    RESET_QUESTION: RESET_QUESTION,
    RESET_DONE: "시연을 처음 상태로 되돌렸어. 시작하려면 하이라고 말해 줘.",
    RESET_CANCEL: "알겠어. 초기화하지 않을게.",
    RESET_TIMEOUT: "초기화를 취소했어.",
}
STATE = ('setup', 'child', 'doll', 'preferences', 'next_topic', 'stage', 'topic', 'item', 'question',
         'pending_name', 'pending_preference', 'comparison_current', 'pending_color', 'color_likes',
         'preference_history', 'name_skip_counts', 'name_reasked', 'retried', 'excluded', 'play_object',
         'post_deadline', 'last_topic', 'last_english_lines', 'rest_until')
PROFILE = ('setup', 'child', 'doll', 'preferences', 'next_topic', 'color_likes', 'preference_history')

def admin_request(text):
    if not isinstance(text, str) or not allowed(text):
        return False
    key = clean(text)
    if re.fullmatch(r'(?:reset(?:[, ]+please)?|please[, ]+reset)', key):
        return True
    return bool(re.fullmatch(r"(?:dolly[, ]+(?:please[, ]+)?reset(?: the demo)?|admin[, ]+reset(?: the demo)?|reset[, ]+dolly)(?:[, ]+please)?", key))

def reset_answer(text):
    key = re.sub(r'\s*,\s*', ' ', clean(text)) if isinstance(text, str) and allowed(text) else ''
    if key in {'yes', 'yes please', 'yes reset', 'yes, reset', 'yes reset please', 'yes, reset please', 'reset', 'reset please', 'please reset'}:
        return 'confirm'
    if key in {'no', 'nope', 'no thanks', 'cancel', 'cancel reset', 'stop', "don't reset", 'do not reset', 'not now', 'no reset', 'no, reset', 'no please'}:
        return 'cancel'
    if key in {'bye', 'goodbye', 'see you later'}:
        return 'farewell'
    if help_intent(text):
        return 'meaning'
    return None

def select_admin_request(dialogue, rows):
    """Rescue an exact request only to ask for confirmation; never authorize erasure."""
    from ._english import YES, NO, NEGATIVE, POSITIVE, UNCERTAIN, OTHER, alias_hits
    from ._current import control_intent, clear_child_name
    from ._base import name_command
    from meaning326 import restart_intent, reason_value
    if len(rows) < 2:
        return ''
    texts = [row['text'] for row in rows if row.get('text') and allowed(row['text'])]
    requests = [text for text in texts if admin_request(text)]
    if not requests:
        return ''
    for text in texts:
        if admin_request(text):
            continue
        key = clean(text)
        if (reset_answer(text) in {'cancel', 'meaning', 'farewell'} or key in YES | NO
            or key in {'hi', 'hello', 'hey', 'stop', 'cancel', 'repeat', 'again', 'again please', 'repeat please', 'say it again'}
            or NEGATIVE.search(key) or POSITIVE.search(key) or UNCERTAIN.search(key) or OTHER.search(key)
            or re.search(r'\b(?:actually|instead|too)\b', key)
            or help_intent(text) or restart_intent(text) or control_intent(text)
            or name_command(text, dialogue.doll or 'Dolly')
            or any(alias_hits(topic, text) for topic in ['food', 'color'])
            or reason_value(dialogue.question, text)
            or re.match(r'^(?:my name is|i am|i\x27m|call me|name)\b', key)
            or re.match(r'^because\b', key)
            or (dialogue.stage == 'child_name' and clear_child_name(text))):
            return ''
    return requests[-1]

class AdminDialogue(SessionDialogue):
    def __init__(self, *args, admin_reset_callback=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.admin_reset_callback = admin_reset_callback
        self._admin_before343 = None

    def can_admin_request(self, text):
        return admin_request(text)

    def result(self, *lines, **details):
        result = super().result(*lines, **details)
        if self.stage == 'admin_reset_confirm' and RESET_QUESTION in result['lines']:
            result.update(lines=[RESET_QUESTION], line_languages=['ko'], admin_reset_prompt=True)
        return result

    def arm_post_timer(self):
        if self.stage == 'admin_reset_confirm':
            self.post_deadline = self.clock() + self.rest_seconds
        else:
            super().arm_post_timer()

    def listening_timeout(self):
        if self.stage == 'admin_reset_confirm' and self.post_deadline is not None:
            return max(0.0, self.post_deadline - self.clock())
        return super().listening_timeout()

    def _restore_admin(self):
        previous = self._admin_before343
        if previous is not None:
            for key, value in previous.items():
                setattr(self, key, copy.deepcopy(value))
        self._admin_before343 = None
        self.arm_post_timer()

    def _cancel_admin(self, message=RESET_CANCEL):
        self._restore_admin()
        return self.result(message, *([self.question] if self.question else []))

    def on_silence(self):
        if self.stage == 'admin_reset_confirm':
            return self._cancel_admin(RESET_TIMEOUT)
        return super().on_silence()

    def explain_previous(self):
        if self.stage == 'admin_reset_confirm':
            self.arm_post_timer()
            return self.result(RESET_QUESTION)
        english = self.last_english_lines[:]
        if any(line in RESET_MEANINGS for line in english):
            self.arm_post_timer()
            return dict(lines=[RESET_MEANINGS.get(line) or translate_line(line) for line in english] + english,
                        stage=self.stage, topic=self.topic, doll=self.doll, meaning_help=True,
                        line_languages=['ko'] * len(english) + ['en'] * len(english))
        return super().explain_previous()

    def handle(self, text, react):
        if self.stage == 'admin_reset_confirm':
            answer = reset_answer(text)
            if answer == 'meaning':
                return self.explain_previous()
            if answer == 'cancel':
                return self._cancel_admin()
            if answer == 'confirm':
                fresh = SessionDialogue(clock=self.clock)
                new_profile = {key: copy.deepcopy(getattr(fresh, key)) for key in PROFILE}
                # Persistence callback must back up and commit before live memory is cleared.
                if not callable(self.admin_reset_callback):
                    raise RuntimeError('Admin reset persistence callback is not installed')
                self.admin_reset_callback(new_profile)
                for key in STATE:
                    setattr(self, key, copy.deepcopy(getattr(fresh, key)))
                self._admin_before343 = None
                return self.result()
            if answer == 'farewell':
                self._restore_admin()
                return super().handle(text, react)
            return self.retry()
        if admin_request(text):
            self._admin_before343 = {key: copy.deepcopy(getattr(self, key)) for key in STATE}
            self.post_deadline = None
            result = self.ask('admin_reset_confirm', RESET_QUESTION)
            self.arm_post_timer()
            return result
        return super().handle(text, react)
