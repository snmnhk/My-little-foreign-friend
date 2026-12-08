"""English recognition only. Script filtering is not an acoustic language detector."""
import json
import re
import unicodedata

RETRY = "Could you say that again?"
TEXT = re.compile(r"[A-Za-z0-9 .,!?;:'\"()/%&+~…‘’“”–—-]+")

def is_asr_annotation(text):
    if not isinstance(text,str):return False
    value=unicodedata.normalize('NFKC',text)
    value=value.strip()
    if re.fullmatch(r"[\[<( ]*(?:speaking in foreign language|foreign language|blank_audio)[\])> .!]*",value,re.I):return True
    return bool(re.fullmatch(r"[\[<(]+\s*(?:inaudible|unintelligible|music|silence|applause)\s*[\])>]+[ .!]*",value,re.I))

def allowed(text):
    if not isinstance(text, str):
        return False
    value = unicodedata.normalize('NFKC', text)
    if is_asr_annotation(value):return False
    return bool(TEXT.fullmatch(value) and re.search('[A-Za-z]', value))

def transcript(result):
    try:
        data = result if isinstance(result, dict) else json.loads(str(result))
        if not isinstance(data, dict):
            return ''
        lang = data.get('lang', '').removeprefix('<|').removesuffix('|>')
        text = data.get('text', '').strip()
        return text if lang == 'en' and allowed(text) else ''
    except (ValueError, TypeError, AttributeError):
        return ''
