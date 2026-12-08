"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
from collections import deque
from ._mixed import MixedDialogue
from ._base import name_command

class VoiceSession:

    def __init__(self, react, *, dialogue=None):
        self.dialogue = MixedDialogue() if dialogue is None else dialogue
        self.react = react
        self.recent = deque(maxlen=64)

    def dispatch(self, event_id, text, *, final=True, playback_active=False, device_audio=False):
        """Return a speech plan for one finalized segment; caller executes it in order."""
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError('A stable nonempty segment ID is required')
        if not isinstance(text, str):
            raise ValueError('Transcript must be a string')
        if self.dialogue.stage == 'resting':
            self.dialogue.expire_rest()
        if not final:
            return self.ignored('partial')
        if event_id in self.recent:
            return self.ignored('duplicate')
        self.recent.append(event_id)
        if device_audio:
            return self.ignored('device_audio')
        value = text.strip()
        if not value or len(value) > 240:
            return self.ignored('empty_or_overlong')
        command = name_command(value, self.dialogue.doll or 'dolly')
        if self.dialogue.stage == 'idle' and command != 'start' and not getattr(self.dialogue,'can_explain',lambda t:False)(value) and not getattr(self.dialogue,'can_admin_request',lambda t:False)(value):
            return self.ignored('waiting_for_call')
        if self.dialogue.stage not in ('idle', 'resting', 'topic_end', 'restart_confirm') and command == 'start':
            return self.ignored('already_active')
        if playback_active and command != 'stop':
            return self.ignored('playback_active')
        result = self.dialogue.handle(value, self.react)
        plan = dict(action='stop_then_speak' if playback_active else 'speak', stage=result['stage'], topic=result['topic'], doll=result['doll'], lines=result['lines'])
        for field in ['meaning_help','line_languages','admin_reset_prompt']:
            if field in result:plan[field]=result[field]
        if 'rest_ms' in result:
            plan['rest_ms'] = result['rest_ms']
        return plan

    def ignored(self, reason):
        return dict(action='ignore', reason=reason, stage=self.dialogue.stage, topic=self.dialogue.topic, doll=self.dialogue.doll or 'dolly', lines=[])
