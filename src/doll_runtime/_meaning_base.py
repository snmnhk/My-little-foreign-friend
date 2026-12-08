"""Mechanically migrated runtime module; see migration_manifest.json for provenance."""
import re
VERSION = 'ko_question_help_v1_1'
GLOSS = {'mom': '엄마', 'mother': '엄마', 'dad': '아빠', 'father': '아빠', 'grandma': '할머니', 'grandpa': '할아버지', 'sister': '여자 형제', 'brother': '남자 형제', 'friend': '친구', 'friends': '친구들', 'family': '가족', 'happy': '기분이 좋은', 'sad': '슬픈', 'hungry': '배가 고픈', 'thirsty': '목이 마른', 'tired': '피곤한', 'scared': '무서운', 'angry': '화가 난', 'shy': '부끄러운', 'fun': '재미있는', 'good': '좋은', 'yummy': '맛있는', 'food': '음식', 'foods': '음식', 'pizza': '피자', 'cheese': '치즈', 'cheese pizza': '치즈 피자', 'rice': '밥', 'bread': '빵', 'apple': '사과', 'apples': '사과', 'banana': '바나나', 'bananas': '바나나', 'soup': '수프', 'milk': '우유', 'water': '물', 'ice cream': '아이스크림', 'juice': '주스', 'chicken': '치킨', 'cake': '케이크', 'cookie': '쿠키', 'cookies': '쿠키', 'animal': '동물', 'animals': '동물', 'dog': '강아지', 'dogs': '강아지', 'cat': '고양이', 'cats': '고양이', 'rabbit': '토끼', 'rabbits': '토끼', 'elephant': '코끼리', 'dinosaurs': '공룡', 'dinosaur': '공룡', 'fox': '여우', 'zoo': '동물원', 'school': '학교', 'home': '집', 'park': '공원', 'playground': '놀이터', 'library': '도서관', 'toy': '장난감', 'toys': '장난감', 'robot': '로봇', 'ball': '공', 'blocks': '블록', 'game': '놀이', 'games': '놀이', 'book': '책', 'books': '책', 'story': '이야기', 'stories': '이야기', 'song': '노래', 'songs': '노래', 'music': '음악', 'red': '빨간색', 'blue': '파란색', 'green': '초록색', 'yellow': '노란색', 'color': '색깔', 'colors': '색깔', 'big': '큰', 'small': '작은', 'warm': '따뜻한', 'cold': '차가운', 'rain': '비', 'snow': '눈', 'weather': '날씨', 'today': '오늘', 'tomorrow': '내일', 'yesterday': '어제', 'play': '놀다', 'eat': '먹다', 'like': '좋아하다', 'talk': '이야기하다', 'clap': '손뼉 치다', 'draw': '그리다', 'sing': '노래하다', 'run': '달리다', 'throw': '던지다'}
WORD_EXPLANATIONS = {'happy': '기분이 좋다는 뜻이야.', 'sad': '슬프다는 뜻이야.', 'hungry': '배가 고프다는 뜻이야.', 'thirsty': '목이 마르다는 뜻이야.', 'tired': '피곤하다는 뜻이야.', 'scared': '무섭다는 뜻이야.', 'angry': '화가 났다는 뜻이야.', 'shy': '부끄럽다는 뜻이야.', 'fun': '재미있다는 뜻이야.', 'good': '좋다는 뜻이야.', 'yummy': '맛있다는 뜻이야.', 'big': '크다는 뜻이야.', 'small': '작다는 뜻이야.', 'warm': '따뜻하다는 뜻이야.', 'cold': '차갑다는 뜻이야.'}
DIRECT = {'what would you like to talk about': '무슨 이야기를 하고 싶은지 물었어.', 'what do you want to talk about': '무슨 이야기를 하고 싶은지 물었어.', 'how can i help you today': '어떤 도움이 필요한지 물었어.', 'how can i help you': '어떤 도움이 필요한지 물었어.', 'what do you like to do': '무엇을 하는 걸 좋아하는지 물었어.', 'what would you like to do': '무엇을 하고 싶은지 물었어.', 'what do you do together': '함께 무엇을 하는지 물었어.', 'what do you like to do together': '함께 무엇을 하며 노는지 물었어.', 'what do you like': '무엇을 좋아하는지 물었어.', 'how do you feel': '기분이 어떤지 물었어.', 'how do you feel today': '오늘 기분이 어떤지 물었어.', 'what makes you sad': '무엇 때문에 슬픈지 물었어.', 'why are you sad': '왜 슬픈지 물었어.', "is there anything in particular that's making you sad": '무엇 때문에 슬픈지 물었어.', 'want to talk': '이야기하고 싶은지 물었어.', 'do you want to talk': '이야기하고 싶은지 물었어.', 'want a break': '잠깐 쉬고 싶은지 물었어.', 'do you want a break': '잠깐 쉬고 싶은지 물었어.', 'want to play': '놀고 싶은지 물었어.', 'do you want to play': '놀고 싶은지 물었어.', 'can you tell me more': '조금 더 이야기해 줄 수 있는지 물었어.', 'can you tell me what happened': '무슨 일이 있었는지 물었어.', 'what happened': '무슨 일이 있었는지 물었어.', "what's wrong": '무슨 일이 있는지 물었어.', 'what is wrong': '무슨 일이 있는지 물었어.', 'are you okay': '괜찮은지 물었어.', 'would you like to talk': '이야기하고 싶은지 물었어.', 'do you feel sad': '슬픈지 물었어.', 'is there something specific you need help with': '어떤 도움이 필요한지 물었어.', 'do you have any favorite toppings': '위에 올려 먹는 재료 중 어떤 걸 좋아하는지 물었어.', 'do you play together': '함께 노는지 물었어.', 'do you want to share': '무슨 일인지 말하고 싶은지 물었어.'}
TOPICS = {'food': '음식', 'animal': '동물', 'game': '놀이', 'color': '색깔', 'book': '책', 'song': '노래', 'toy': '장난감'}

def particle(word, pair='을를'):
    c = ord(word[-1]) if word else 0
    batchim = 44032 <= c <= 55215 and (c - 44032) % 28 != 0
    return pair[0] if batchim else pair[1]

def clean(s):
    return re.sub('\\s+', ' ', s.lower().replace('’', "'").strip(' .!?'))

def noun(s):
    s = clean(s)
    s = re.sub('^(?:a|an|the|your|my|any other|other)\\s+', '', s)
    s = re.sub('\\s+too$', '', s)
    return GLOSS.get(s) or {'her': '그 사람', 'him': '그 사람', 'them': '그 사람들', 'mommy': '엄마', 'daddy': '아빠'}.get(s)

def last_english(history):
    for m in reversed(history):
        if m['role'] == 'assistant' and re.search('[A-Za-z]', m['content']) and (not re.search('[가-힣一-鿿]', m['content'])):
            return m['content']
    return None

def question_meaning(source):
    chunks = re.findall('[^.!?]+\\?', source)
    q = clean(chunks[-1] if chunks else source)
    if q in DIRECT:
        return (DIRECT[q], q)
    m = re.fullmatch('you (?:feel|are) (happy|sad|hungry|thirsty|tired|scared),? right', q)
    if m:
        meanings = {'happy': '기분이 좋은지', 'sad': '슬픈지', 'hungry': '배가 고픈지', 'thirsty': '목이 마른지', 'tired': '피곤한지', 'scared': '무서운지'}
        return (meanings[m[1]] + ' 물었어.', 'feeling_tag')
    m = re.fullmatch('your (.+) is (nice|kind|good),? right', q)
    if m:
        n = noun(m[1])
        quality = {'nice': '다정한지', 'kind': '친절한지', 'good': '좋은 분인지'}[m[2]]
        if n:
            return (f"{n}{particle(n, '이가')} {quality} 물었어.", 'person_tag')
    m = re.fullmatch('what (food|animal|game|color|book|song|toy)s? do you like(?: best)?', q)
    if m:
        n = TOPICS[m[1]]
        return (f'어떤 {n}{particle(n)} 좋아하는지 물었어.', 'what_topic_like')
    m = re.fullmatch("(?:what is|what\\'s) your favorite (food|animal|game|color|book|song|toy)", q)
    if m:
        n = TOPICS[m[1]]
        return (f'가장 좋아하는 {n}{particle(n)} 물었어.', 'favorite_topic')
    m = re.fullmatch('do you (?:also )?like (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f'{n}{particle(n)} 좋아하는지 물었어.', 'like_known_noun')
    m = re.fullmatch('(?:what do you (?:like to )?do|what do you play) with (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f"{n}{particle(n, '과와')} 함께 무엇을 하는지 물었어.", 'do_with_person')
    m = re.fullmatch('do you (play|eat|read|sing|draw) with (.+)', q)
    if m:
        n = noun(m[2])
        action = {'play': '노는지', 'eat': '먹는지', 'read': '책을 읽는지', 'sing': '노래하는지', 'draw': '그림을 그리는지'}[m[1]]
        if n:
            return (f"{n}{particle(n, '과와')} 함께 {action} 물었어.", 'activity_with_person')
    m = re.fullmatch('what do you (?:like|love)(?: most)? about (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f'{n}의 어떤 점이 좋은지 물었어.', 'like_about_person')
    m = re.fullmatch('(?:do you )?want to talk about (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f'{n} 이야기를 하고 싶은지 물었어.', 'talk_about_noun')
    m = re.fullmatch('are you (happy|sad|hungry|thirsty|tired|scared)(?: today)?', q)
    if m:
        meanings = {'happy': '기분이 좋은지', 'sad': '슬픈지', 'hungry': '배가 고픈지', 'thirsty': '목이 마른지', 'tired': '피곤한지', 'scared': '무서운지'}
        return (meanings[m[1]] + ' 물었어.', 'feeling_check')
    m = re.fullmatch('did you have (?:a )?good time (?:at|in) (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f'{n}에서 재미있었는지 물었어.', 'good_time_at_place')
    m = re.fullmatch('did you see (.+)', q)
    if m:
        n = noun(m[1])
        if n:
            return (f'{n}{particle(n)} 봤는지 물었어.', 'see_known_noun')
    m = re.fullmatch('who do you (?:play|eat|go)(?: (.+?))? with', q)
    if m:
        return ('누구와 함께 하는지 물었어.', 'who_with')
    if q == 'do you want to make one together':
        food = next((GLOSS[w] for w in ['pizza', 'cake', 'soup', 'bread'] if re.search('\\b' + w + '\\b', source.lower())), None)
        if food:
            return (f'{food}{particle(food)} 함께 만들고 싶은지 물었어.', 'make_food_together')
    return (None, None)

def word_explanation(word):
    if word in WORD_EXPLANATIONS:
        return WORD_EXPLANATIONS[word]
    meaning = GLOSS[word]
    c = ord(meaning[-1])
    suffix = '이라는' if 44032 <= c <= 55215 and (c - 44032) % 28 else '라는'
    return meaning + suffix + ' 뜻이야.'

def requested_word(text):
    words = re.findall('[A-Za-z]+', text.lower())
    stop = {'what', 'does', 'do', 'is', 'the', 'mean', 'meaning', 'of', 'in', 'korean', 'please', 'that', 'this'}
    candidates = [w for w in words if w not in stop]
    if len(candidates) == 1 and candidates[0] in GLOSS:
        return candidates[0]
    joined = ' '.join(candidates)
    if joined in GLOSS:
        return joined
    return None

def explain(history, text, help_count=1, variant='repair_B', anchor=None):
    source = anchor or last_english(history)
    word = requested_word(text)
    if not word and source and (clean(source) in GLOSS):
        word = clean(source)
    if word:
        response = word_explanation(word)
        matched = 'word_gloss'
        complete = True
    elif source:
        response, matched = question_meaning(source)
        complete = response is not None
        if response and "let's talk about something happy" in source.lower():
            response += ' 기분 좋은 이야기를 해보자는 말이야.'
        elif response and "let's play something fun" in source.lower():
            response += ' 재미있는 놀이를 해보자는 말이야.'
        if response and help_count > 1:
            easier = {'무엇을 하는 걸 좋아하는지 물었어.': "'뭐 하는 게 좋아?'라는 말이야.", '무슨 이야기를 하고 싶은지 물었어.': "'무슨 얘기 할까?'라는 말이야.", '이야기하고 싶은지 물었어.': "'말하고 싶어?'라고 물은 거야.", '왜 슬픈지 물었어.': "'왜 슬퍼?'라는 말이야.", '무엇 때문에 슬픈지 물었어.': "'무슨 일로 슬퍼?'라는 말이야."}
            response = easier.get(response, '쉽게 말하면, ' + response)
        if not response:
            known = [w for w in re.findall('[a-z]+', source.lower()) if w in GLOSS]
            if known and help_count == 1:
                w = known[-1]
                response = f"문장 전체는 정확히 풀이하기 어려워. '{w}': " + word_explanation(w)
                matched = 'partial_word_only'
            else:
                response = '이 문장은 정확히 설명하기 어려워. 다른 쉬운 이야기로 바꿔 볼까?'
                matched = 'unsupported_honest'
    else:
        response = '어떤 영어 말이 어려웠는지 알려 줘.'
        matched = 'no_previous_english'
        complete = False
    return {'response': response, 'variant': variant, 'response_source': 'app_meaning_help', 'meaning_help_rule': matched, 'meaning_complete': complete, 'meaning_anchor': word or source, 'meaning_scope': 'word_or_last_question', 'meaning_help_version': VERSION, 'output_language': 'KO_HELP', 'language_blocked': False, 'language_retry_count': 0, 'language_attempts': [], 'meaning_help_fallback': False, 'generation_seconds': 0, 'input_tokens': 0, 'output_tokens': 0, 'eos_reached': True}
