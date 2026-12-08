"""Review candidate322: bounded audio context; preserve decoded words."""
SAMPLE_RATE=16000
SHORT_MAX_SECONDS=4.0
SHORT_AUDIO_CTX=256

def audio_context(sample_count):
    return SHORT_AUDIO_CTX if 0<sample_count<=int(SAMPLE_RATE*SHORT_MAX_SECONDS) else 0

def decoder_text(raw):
    text=raw.strip().removeprefix('- ').strip()
    # Some short-context decodes wrap a complete utterance in quotation marks.
    # Remove only a balanced outer pair; never change words or inner apostrophes.
    if len(text)>=2 and (text[0],text[-1]) in {('"','"'),("'","'"),('“','”'),('‘','’')}:
        text=text[1:-1].strip()
    return text
