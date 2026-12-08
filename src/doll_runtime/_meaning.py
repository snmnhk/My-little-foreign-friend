"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
from . import _meaning_base as existing
import re
CONTEXT_WORDS = {'crunchy': ('\\bcrunchy\\b', '씹을 때 바삭하거나 아삭하다는 뜻이야.'), 'still': ('\\bstill like\\b', '예전처럼 지금도 좋아하는지 물을 때 쓰는 말이야.'), 'light': ('\\blight (?:blue|green|purple|pink|red|yellow|orange|brown|gray|grey)\\b', '여기서는 색이 진하지 않고 연하다는 뜻이야.')}
QUESTIONS = {"what's your name": '이름이 뭐냐고 물었어.', 'what should i call you': '내가 너를 뭐라고 부르면 좋을지 물었어.', 'what name would you give me': '내 이름을 뭐로 지어 줄지 물었어.', 'what games or toys do you like': '어떤 놀이나 장난감을 좋아하는지 물었어.'}

def help_then_resume(question, request):
    """Return the explanation and the pending question as separate utterances."""
    anchor = existing.clean(question)
    word_match = re.match('^([a-z]+)\\s*(?:가|이|는|은)?\\s*무슨\\s*뜻', request.lower().strip())
    if word_match and word_match[1] in CONTEXT_WORDS:
        pattern, gloss = CONTEXT_WORDS[word_match[1]]
        if re.search(pattern, anchor):
            return (gloss, question, True)
        return ('그 말이 이 질문에서 어떤 뜻인지 확인하기 어려워.', question, False)
    if not word_match and anchor in QUESTIONS:
        return (QUESTIONS[anchor], question, True)
    result = existing.explain([], request, anchor=question)
    if result['meaning_complete']:
        return (result['response'], question, True)
    return ('이 질문을 정확히 설명하기 어려워.', question, False)
