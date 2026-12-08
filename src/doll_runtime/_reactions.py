"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
NEUTRAL = ('I see.', 'Thanks for telling me!')
REASONS = {'cheese': 'You like the cheese!', 'lots of cheese': 'You like the cheese!', 'because it has cheese': 'You like the cheese!', 'it has lots of cheese': 'You like the cheese!', 'too dry': 'The bread feels too dry.', 'the bread is too dry': 'The bread feels too dry.', 'it tastes like the sea': 'It tastes like the sea.', 'too oily': 'It feels too oily.', 'soft': 'It feels soft.', 'it is soft': 'It feels soft.', 'fast': 'It goes fast!', 'it goes fast': 'It goes fast!', 'sky': 'It reminds you of the sky!', 'like the sky': 'It reminds you of the sky!', 'it looks like the sky': 'It reminds you of the sky!', 'it is too spicy': 'It tastes too spicy.', 'i can make animal shapes': 'You make animal shapes!', 'it reminds me of ice cream': 'It reminds you of ice cream!'}

def options_for(text):
    key = re.sub('\\s+', ' ', text.casefold().strip(' .!?'))
    reaction = REASONS.get(key)
    return (reaction, *NEUTRAL) if reaction else NEUTRAL

def selected_reply(options, raw, complete):
    match = re.fullmatch(r'([1-3])\.?', raw) if complete else None
    if match and int(match[1]) <= len(options):
        return options[int(match[1]) - 1]
    return None


def resolve(options, raw, complete):
    selected = selected_reply(options, raw, complete)
    if selected is not None:
        return (selected, 'qwen_selected')
    return (options[0], 'app_fallback')
