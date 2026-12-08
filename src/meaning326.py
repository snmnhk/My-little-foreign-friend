"""Bounded English intent/reason interpretation and Korean explanation only on request."""
from collections import defaultdict
import re
from reason_data326 import DATA
from review_rules326 import RULES

TRANSLATIONS=DATA['translations'];COLORS=set(DATA['by_sheet']['색깔'])
PLURALS={'omelets':'omelet','rice cakes':'rice cake','apples':'apple','bananas':'banana','grapes':'grape','oranges':'orange','pears':'pear',
 'strawberries':'strawberry','potatoes':'potato','tomatoes':'tomato','sandwiches':'sandwich','hamburgers':'hamburger',
 'eggs':'egg','cookies':'cookie','vegetables':'vegetable','rice balls':'rice ball'}
LEGACY_KO={'pizza':'피자','cheese bread':'치즈빵','seaweed soup':'미역국','rice ball':'주먹밥','omelet':'오믈렛',
 'tteokbokki':'떡볶이','rice cake':'떡','yogurt':'요거트','ice cream':'아이스크림','strawberry ice cream':'딸기 아이스크림','korean melon':'참외'}
SPOKEN_MEANINGS={};ROTATION=defaultdict(int);_FOOD_CONSENSUS={}

def legacy_food_reason(preference,target,utterance):
    from doll_runtime._base import ITEMS
    if target not in {r[0] for r in ITEMS['food']}:return None
    if preference not in _FOOD_CONSENSUS:
        plural={singular:plural for plural,singular in PLURALS.items()}
        references=[DATA['questions']['why do you '+preference+' '+plural.get(word,word)] for word in DATA['by_sheet']['음식']]
        first=references[0]
        # Only unanimous generic meanings across ALL original foods transfer to legacy items.
        # Exact exceptions/ambiguous meanings (e.g. tea I'm cold) are never generalized.
        _FOOD_CONSENSUS[preference]={u:code for u,code in first.items() if code>=0 and all(ref.get(u)==code for ref in references[1:])}
    return _FOOD_CONSENSUS[preference].get(utterance)


def key(text):
    return re.sub(r'\s+',' ',text.replace('’',"'").strip().lower()).strip(' .!?')

def help_intent(text):
    t=key(text)
    return t in {"what's that mean","what's the mean","what does that mean","what does this mean","what does it mean",
        'what do you mean','what you mean','what that mean','what mean','that mean','meaning','meaning please','mean',
        'what does mean','what is that mean','what is the meaning','what meaning','mean please',"i don't understand",'i do not understand',"don't understand"} or bool(re.fullmatch(r'what does (?:the word )?[a-z]+ mean',t))

def restart_intent(text):
    return key(text) in {"let's talk again",'let us talk again','talk again','again talk',"let's talk","let's again",'talk with me again',
        'can we talk again','can i talk again','i want to talk again','i wanna talk again','talk again please','again please talk'}

def canonical_question(question):
    q=key(question)
    m=re.fullmatch(r"why (?:don't|do not) you like (.+?)(?: anymore)?",q)
    if m:return 'why do you dislike '+m[1]
    return q

def reason_context(question):
    q=canonical_question(question);m=re.fullmatch(r'why do you (like|dislike) (.+)',q)
    return (q,m[1],m[2]) if m else None

def exact_review_action(question,text):
    q=key(question);u=key(text)
    return next((r['action'] for r in RULES if key(r['question'])==q and key(r['utterance'])==u),None)

def _reason_value_original334(question,text):
    context=reason_context(question)
    if not context:return None
    q,preference,target=context;u=key(text)
    # User328: red/hot means a visual warm/hot impression, not the child's body temperature.
    if target=='red':
        hot=re.fullmatch(r"(?:(?:it's|it is) )?(not )?(too )?hot(?: it is)?",u)
        if hot:return dict(kind='color_feature',value='hot',sense='color_impression',negated=bool(hot[1]),degree='too' if hot[2] else None,preference=preference,target=target)
    index=DATA['questions'].get(q,{}).get(u)
    if q not in DATA['questions']:
        index=legacy_food_reason(preference,target,u)
    if index is not None:
        return dict(DATA['meanings'][index],preference=preference,target=target) if index>=0 else None
    # Explicit color resemblance seen in actual dialogue; no bare-color inference.
    m=re.fullmatch(r"(?:it looks|it's|it is) (not )?like (?:the )?color ([a-z]+)",u)
    explicit_color=bool(m)
    if not m:m=re.fullmatch(r"(?:it looks|it's|it is) (not )?like ([a-z]+)",u)
    if m and m[2] in COLORS and (m[2]!='orange' or explicit_color):
        return dict(kind='resemblance',value=m[2],sense='color',negated=bool(m[1]),degree=None,preference=preference,target=target)
    return None


_REVIEWED_REASON334={(canonical_question(r['question']),key(r['utterance'])) for r in RULES}

def _reviewed_reason334(question,text):
    return (canonical_question(question),key(text)) in _REVIEWED_REASON334


def _shared_reason334(question,text):
    """Share a grounded reason across question polarity, without copying reviewed exceptions."""
    context=reason_context(question)
    if not context:return None
    q,preference,target=context
    original=_reason_value_original334(question,text)
    # Exact user decisions and distinct already-established meanings take precedence.
    if original or _reviewed_reason334(question,text):return original
    opposite='why do you '+('dislike' if preference=='like' else 'like')+' '+target
    # An exact tea/apple/etc. decision is not a rule for a new question context.
    if _reviewed_reason334(opposite,text):return None
    shared=_reason_value_original334(opposite,text)
    return dict(shared,preference=preference,target=target) if shared else None



def causal_body336(text):
    """Remove one leading causal marker only; keep the complete reason and raw ASR elsewhere."""
    value=key(text)
    if value=='because':return None
    if value.startswith('because'):
        match=re.fullmatch(r'because(?: +|, *)(.+)',value)
        if not match:return None
        value=match[1].strip()
        if value.startswith('because'):return None
    return value


def reason_value(question,text):
    body=causal_body336(text)
    return _shared_reason334(question,body) if body else None


def korean_word(word,*,color=False):
    w=PLURALS.get(word,word)
    if w=='orange' and color:return '주황색'
    return re.sub(r'\s*\([^)]*\)','',TRANSLATIONS.get(w,LEGACY_KO.get(w,w))).strip()

def object_particle(word):
    c=ord(word[-1]) if word else 0
    return word+('을' if 0xAC00<=c<=0xD7A3 and (c-0xAC00)%28 else '를')

def article(word,color=False):
    if color:return word
    special={'sky':'the sky','sea':'the sea','sun':'the sun','leaf':'a leaf','flower':'a flower','rainbow':'a rainbow','shadow':'a shadow'}
    if word in special:return special[word]
    return ('an ' if word[0] in 'aeiou' else 'a ')+word if word in PLURALS.values() else word

def reason_options(question,text,*,rotate=True):
    r=reason_value(question,text)
    if not r:return ()
    target=r['target'];plural=target in PLURALS
    pronoun='they' if plural else 'it';be='are' if plural else 'is'
    value=r['value'];neg=r['negated'];degree='too ' if r.get('degree')=='too' else ''
    phrase=('not ' if neg else '')+degree+value
    target_ko=korean_word(target,color=target in COLORS);value_ko=korean_word(value,color=r.get('sense')=='color' or (r['kind']!='resemblance' and value in COLORS))
    if r.get('sense')=='color_impression' and value=='hot':value_ko='뜨거운'
    feature_ko=('너무 ' if degree else '')+value_ko+' 느낌'+('은 아니구나' if neg else '이 드는구나')
    preference=r['preference'];verb='like' if preference=='like' else "don't like"
    reason_ko=f'{object_particle(target_ko)} '+('좋아하는' if preference=='like' else '좋아하지 않는')+' 이유를 알겠어.'
    if r['kind']=='feeling':
        feeling=("don't feel " if neg else 'feel ')+degree+value
        predicates={'happy':('기쁘구나','기쁘지는 않구나'),'excited':('신나는구나','신나지는 않는구나'),
            'sad':('슬프구나','슬프지는 않구나'),'scared':('무섭구나','무섭지는 않구나'),
            'warm':('몸이 따뜻하구나','몸이 따뜻하지는 않구나'),'cold':('춥구나','춥지는 않구나'),'hot':('덥구나','덥지는 않구나')}
        feeling_ko=('너무 ' if degree else '')+predicates.get(value,(value_ko+' 기분이구나',value_ko+' 기분은 아니구나'))[int(neg)]
        pair=[(f'You {feeling}. Thanks for telling me!',feeling_ko+'. 말해 줘서 고마워!'),
              (f'Now I understand! You {feeling} when you see {target}.','이제 알겠어! '+object_particle(target_ko)+' 볼 때 '+feeling_ko+'.'),
              (f'You {feeling}. I understand how you feel.',feeling_ko+'. 네 기분을 이해해.')]
    else:
        if r['kind']=='resemblance':
            phrase=('not ' if neg else '')+'like '+article(value,color=r.get('sense')=='color')
            feature_ko=object_particle(value_ko)+' 닮'+('지는 않았구나' if neg else '았구나')
        pair=[(f'You {verb} {target} because {pronoun} {be} {phrase}. Thanks for telling me!',feature_ko+'. '+reason_ko+' 말해 줘서 고마워!'),
              (f'You said {pronoun} {be} {phrase}. Now I understand!',feature_ko+'. 이제 무슨 말인지 알겠어!'),
              (f'{phrase[0].upper()+phrase[1:]}? Got it! Thanks for sharing your reason.',feature_ko+'. 이유를 말해 줘서 고마워!')]
    for en,ko in pair:SPOKEN_MEANINGS[en]=ko
    if rotate:
        token=(r['kind'],value,neg,r.get('degree'),preference);i=ROTATION[token]%len(pair);ROTATION[token]+=1
        pair=pair[i:]+pair[:i]
    return tuple(en for en,ko in pair)

def translate_line(line):
    if line in SPOKEN_MEANINGS:return SPOKEN_MEANINGS[line]
    t=line.strip();q=key(t)
    parts=re.split(r'(?<=[.!?])\s+',t)
    if len(parts)>1:return ' '.join(translate_line(p) for p in parts)
    fixed={"could you say that again":"다시 한 번 말해 줄래?",'food or colors':'음식과 색깔 중 무엇을 이야기할까?',
        'what food do you like':'좋아하는 음식이 뭐니?',"what's your favorite color":'가장 좋아하는 색은 뭐니?',
        'what do you like now':'그럼 이제 무엇을 좋아하니?',"what's your name":'너의 이름은 뭐니?',
        'what is your name':'너의 이름은 뭐니?',"i'm dolly":'내 이름은 돌리야.',
        'do you want to talk with me again':'나와 다시 이야기하고 싶니?',"i'm leaving":'나는 이제 갈게.',
        'see you later':'다음에 또 보자.','goodbye':'잘 가!','i see':'알겠어.',
        'please say yes or no':'맞으면 예스, 아니면 노라고 말해 줘.','okay': '알겠어!',
        "let's talk about food":'음식 이야기를 하자.',"let's talk about colors":'색깔 이야기를 하자.'}
    if q in fixed:return fixed[q]
    if re.fullmatch(r'hi(?:, .+)?|hello(?:, .+)?',q):return '안녕!'
    if q.startswith('nice to meet you'):return '만나서 반가워!'
    m=re.fullmatch(r'do you still like (.+)',q)
    if m:return '지금도 '+object_particle(korean_word(m[1],color=m[1] in COLORS))+' 좋아하니?'
    m=re.fullmatch(r'do you like (.+) (too|now)',q)
    if m:
        word=korean_word(m[1],color=m[1] in COLORS)
        return word+'도 좋아하니?' if m[2]=='too' else object_particle(word)+' 이제 좋아하니?'
    context=reason_context(t)
    if context:
        _,preference,target=context
        return ('이제 ' if 'anymore' in q else '')+object_particle(korean_word(target,color=target in COLORS))+(' 좋아하는 이유가 뭐니?' if preference=='like' else ' 좋아하지 않는 이유가 뭐니?')
    parts=re.split(r'(?<=[.!?])\s+',t)
    if len(parts)>1:
        translated=[translate_line(p) for p in parts]
        return ' '.join(translated)
    return '방금 한 말의 뜻을 아직 정확하게 설명하기 어려워. 같은 영어 문장을 다시 말해 줄게.'
