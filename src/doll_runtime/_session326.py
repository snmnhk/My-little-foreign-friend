"""Approved326: current-only preferences, grounded reasons, topic-end dialogue and Korean help."""
import copy,re,random
from ._current import CurrentDialogue,CURRENT_TOPICS,COLORS,binary_answer,contextual_dislike,control_intent,topic_target
from ._english import clean,YES,NO,UNCERTAIN,OTHER
from .language import RETRY,allowed
from meaning326 import help_intent,restart_intent,reason_context,reason_value,reason_options,translate_line,exact_review_action,DATA,PLURALS
from ._base import ITEMS,ITEM_INDEX,name_command

# Complete the user-designated food vocabulary; preserve older catalogue entries as history-compatible aliases.
_plural_form={singular:plural for plural,singular in PLURALS.items()}
for _word in DATA['by_sheet']['음식']:
    _item=_plural_form.get(_word,_word)
    if _item not in ITEM_INDEX:
        _row=(_item,_item,(_word,) if _item!=_word else (), 'pizza' if _item!='pizza' else 'apples', 'apples' if _item!='apples' else 'pizza')
        ITEMS['food'].append(_row);ITEM_INDEX[_item]=_row

FOODS=tuple(_plural_form.get(word,word) for word in DATA['by_sheet']['음식'])

POST_STAGES={'topic_end','restart_confirm'}
REASON_STAGES={'reason','new_reason','far_reason','old_no_reason','related_no_reason'}
FAREWELL="I'm leaving. See you later."

class SessionDialogue(CurrentDialogue):
    def __init__(self,*a,food_rng=None,**kw):
        super().__init__(*a,**kw)
        self.post_deadline=None;self.last_topic=None;self.last_english_lines=[]
        self.food_rng=food_rng or random.SystemRandom()

    def normalize_profile(self):
        super().normalize_profile()
        current=self.preferences.get('color');self.color_likes={current:True} if current else {}
        # Historical selections remain historical, never read as current likes.
        self.preference_history=[h for h in self.preference_history if h.get('preference')!='dislike' and not str(h.get('source','')).endswith('_no')]
        for h in self.preference_history:h['is_current']=False
        for topic,target in self.preferences.items():
            if topic not in CURRENT_TOPICS:continue
            matches=[h for h in self.preference_history if h.get('topic')==topic and h.get('target')==target]
            if matches:matches[-1]['is_current']=True
            else:self.preference_history.append(dict(topic=topic,target=target,source='profile_reconciliation326',is_current=True))

    def item_polarity(self,text):
        if contextual_dislike(self,text):return False
        return super().item_polarity(text)

    def _sync_preferences(self,before):
        current=self.preferences.get('color');self.color_likes={current:True} if current else {}
        for topic in CURRENT_TOPICS:
            if before.get(topic)==self.preferences.get(topic):continue
            for h in self.preference_history:
                if h.get('topic')==topic:h['is_current']=False
            target=self.preferences.get(topic)
            if target:self.preference_history.append(dict(topic=topic,previous=before.get(topic),target=target,
                source='current_preference_selected326',is_current=True))

    def remember_color(self,color,source,reject_previous=False):
        self.preferences['color']=color;self.color_likes={color:True}

    def reject_compared_color(self,source):
        if self.preferences.get('color')==self.item:self.preferences.pop('color',None)
        self.comparison_current=None
        return self.ask('related_no_reason',f"Why don't you like {self.item}?")

    def ask_food_comparison(self):
        current=self.preferences.get('food')
        if not current:return self.start_topic('food')
        normalized=_plural_form.get(current,current)
        choices=[food for food in FOODS if food!=normalized]
        self.comparison_current=current
        self.item=self.food_rng.choice(choices)
        return self.ask('food_compare',f'Do you like {self.item} too?')

    def start_topic(self,key,prefix=''):
        self.post_deadline=None
        result=super().start_topic(key,prefix)
        if key in CURRENT_TOPICS:self.last_topic=key;self.next_topic=(CURRENT_TOPICS.index(key)+1)%2
        return result

    def finish(self,reaction='',**details):
        self.last_topic=self.topic or self.last_topic
        self.stage='topic_end';self.question='';self.retried=False;self.arm_post_timer()
        return self.result(reaction,**details)

    def result(self,*lines,**details):
        from ._mixed import PICK_HELP
        binary_retries={'Please say yes or no.','Could you say yes or no?','Can you say yes or no?',
            'Which color do you like? Blue or yellow?','Which food do you like? Apples or pizza?',
            'Which one do you like best?',*PICK_HELP.values()}
        return super().result(*(RETRY if line in binary_retries else line for line in lines),**details)

    def close(self,reaction='',farewell=None,**details):
        self.stage='idle';self.question='';self.topic=None;self.excluded=None
        self.pending_color=None;self.comparison_current=None;self.pending_preference=None;self.post_deadline=None
        return self.result(reaction,farewell or FAREWELL,**details)

    def expire_rest(self):
        # The audio loop emits the farewell on a real silence timeout; never drop it here.
        return None

    def retry(self,note=''):
        return self.result(RETRY,*([self.question] if self.question else []))

    def arm_post_timer(self):
        self.post_deadline=self.clock()+self.rest_seconds if self.stage in POST_STAGES else None

    def listening_timeout(self):
        return max(0.0,self.post_deadline-self.clock()) if self.stage in POST_STAGES and self.post_deadline is not None else None

    def on_silence(self):
        return self.close() if self.stage in POST_STAGES else self.result()

    def record_output(self,plan):
        if not plan.get('meaning_help'):
            lines=[line for line in plan.get('lines',[]) if allowed(line)]
            if lines:self.last_english_lines=lines[:]

    def can_explain(self,text):
        return bool(self.last_english_lines) and help_intent(text)

    def explain_previous(self):
        english=self.last_english_lines[:] or ([self.question] if self.question else ['Hi!'])
        korean=[translate_line(line) for line in english]
        self.arm_post_timer()
        return dict(lines=korean+english,stage=self.stage,topic=self.topic,doll=self.doll,
            meaning_help=True,line_languages=['ko']*len(korean)+['en']*len(english))

    def choose(self,excluded=None,prefix=''):
        return self.retry()

    def restart_other_topic(self):
        other=topic_target(self,'switch_topic')
        return self.start_topic(other,"Okay! Let's talk about "+('colors' if other=='color' else 'food')+'.')

    def handle(self,text,react):
        before=copy.deepcopy(self.preferences)
        old_stage,old_question=self.stage,self.question
        result=self._handle_session(text,react)
        if (old_question and self.stage==old_stage and self.question==old_question and result.get('lines')==[old_question]
            and clean(text) not in {'again','again please','repeat please','say it again'}
            and not control_intent(text) and not restart_intent(text)):
            result['lines']=[RETRY,old_question]
        self._sync_preferences(before)
        return result

    def _handle_session(self,text,react):
        key=clean(text)
        from ._current import DEPARTURES
        repeated_bye=bool(re.fullmatch(r'(?:bye[ ,!-]*){1,3}(?:dolly)?',key))
        if name_command(text,self.doll or 'Dolly')=='stop' or key in DEPARTURES or repeated_bye or key=='stop':return self.close(farewell='Goodbye!')
        if help_intent(text) and (self.stage!='idle' or self.last_english_lines):return self.explain_previous()
        if self.stage!='idle' and self.setup==2 and self.stage not in {'child_name','doll_name','confirm_name'}:
            intent=control_intent(text)
            if intent=='switch_topic':return self.restart_other_topic()
            if intent in CURRENT_TOPICS:return self.start_topic(intent)
        if self.stage!='idle' and self.setup==2 and restart_intent(text):return self.restart_other_topic()
        if self.stage in POST_STAGES:
            if key in {'again','again please'}:return self.restart_other_topic()
            if key in {'bye','goodbye','see you','see you later','stop','i want a break'}:return self.close()
            if self.stage=='restart_confirm':
                if key in YES|{'sure','okay','ok','yes again','yes i do','i want to'}:return self.restart_other_topic()
                if key in NO|{'not now','no more',"don't talk",'do not talk',"no i don't",'no i do not',"i don't want to","don't",'not again'}:return self.close()
                return self.result('Please say yes or no.','Do you want to talk with me again?')
            return self.ask('restart_confirm','Do you want to talk with me again?')
        if exact_review_action(self.question,text)=='reask':return self.result(RETRY,self.question)
        if self.stage=='still' and self.topic in CURRENT_TOPICS and not self.pending_preference:
            if re.match(r'^(?:actually[, ]+)?i like\b',key):
                replacement=self.select_item(text)
                if replacement and replacement!=self.preferences.get(self.topic):
                    self.preferences[self.topic]=replacement;self.item=replacement
                    self.pending_color=None;self.comparison_current=None
                    return self.ask('new_reason',f'Why do you like {replacement}?')
            # Preserve explicit replacements/corrections in the inherited color handler.
            ambiguous=UNCERTAIN.search(key) or OTHER.search(key) or (re.search(r'\byes\b',key) and re.search(r'\bno\b',key))
            answer=None if ambiguous else (binary_answer(text,self.item) if self.topic=='color' else self.item_polarity(text))
            if answer is False:
                target=self.item;self.preferences.pop(self.topic,None)
                return self.ask('old_no_reason',f"Why don't you like {target} anymore?")
            if answer is True and self.topic=='food':return self.ask_food_comparison()
        if self.topic=='food' and self.stage=='food_compare' and not self.pending_preference:
            if self.preferences.get('food')!=self.comparison_current:return self.start_topic('food')
            if key in {'again','again please','repeat please','say it again'}:return self.result(self.question)
            mixed=(re.search(r'\byes\b',key) and re.search(r"\b(?:no|not|don't|do not|dislike|hate)\b",key)) or (re.search(r'\bno\b',key) and re.search(r'\bi (?:like|love|enjoy|prefer)\b',key))
            answer=None if mixed else binary_answer(text,self.item,'food')
            if answer is None:return self.retry()
            self.comparison_current=None
            if answer is False:return self.ask('related_no_reason',f"Why don't you like {self.item}?")
            self.preferences['food']=self.item
            return self.ask('reason',f'Why do you like {self.item}?')
        if self.topic=='food' and self.stage in {'related','far'} and not self.pending_preference:
            answer=self.item_polarity(text)
            if answer is False:return self.ask('related_no_reason',f"Why don't you like {self.item}?")
            if answer is True:
                self.preferences['food']=self.item
                return self.ask('new_reason',f'Why do you like {self.item}?')
        if self.stage in REASON_STAGES:
            # Keep controls and departures before reason interpretation.
            if key in {'hi','hello','hey','again','again please','repeat please','say it again'}:return self.result(self.question)
            from ._current import DEPARTURES
            if control_intent(text) or key in DEPARTURES:return super().handle(text,react)
            if key.startswith('i like '):
                target=self.select_item(text)
                if target and target!=self.preferences.get(self.topic):
                    self.preferences[self.topic]=target;self.item=target
                    return self.ask('new_reason',f'Why do you like {target}?')
            m=re.fullmatch(r"(?:actually[, ]+)?i (don't|do not) like (.+)",key)
            if m and not UNCERTAIN.search(key) and not OTHER.search(key):
                from ._english import alias_hits
                targets=alias_hits(self.topic,m[2])
                if len(targets)==1:
                    target=next(iter(targets));was_current=self.preferences.get(self.topic)==target
                    if was_current:self.preferences.pop(self.topic,None)
                    self.item=target
                    return self.ask('old_no_reason' if was_current else 'related_no_reason',
                        f"Why don't you like {target} anymore?" if was_current else f"Why don't you like {target}?")
            # An explicit correction chooses a new preference; never discard its negation.
            if re.match(r'^(?:actually\b|no[, ]|not .+[,])',key) and not UNCERTAIN.search(key) and not OTHER.search(key):
                corrected=re.sub(r'^no[, ]+','',text,flags=re.I)
                if key.startswith('not ') and ',' in text:corrected=text.rsplit(',',1)[-1].strip()
                target=self.select_item(corrected)
                if target and target!=self.preferences.get(self.topic):
                    self.preferences[self.topic]=target;self.item=target
                    return self.ask('new_reason',f'Why do you like {target}?')
            value=reason_value(self.question,text)
            if not value:return self.result(RETRY,self.question)
            pool=reason_options(self.question,text,rotate=False)
            answer,source,draft=react(self.question,text)
            if answer not in pool:answer=pool[0];source='grounded_reason_fallback326'
            details=dict(reaction_source=source,raw=draft)
            if self.stage=='old_no_reason':return self.ask('new_pick','What do you like now?',answer,**details)
            # A completed final reason ends this topic and starts the silent restart window.
            return self.finish(answer,**details)
        return super().handle(text,react)
