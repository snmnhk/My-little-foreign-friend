"""Approved Dolly introduction, direct child names and color comparison."""
import random
import re
from ._english import EnglishDialogue, clean, YES, NO, UNCERTAIN, OTHER, POSITIVE, NEGATIVE
from ._base import name_command, mentions, ITEMS
from .language import allowed

COLORS=tuple(row[0] for row in ITEMS['color'])
CURRENT_TOPICS=('color','food')
SWITCH_TOPIC={'change topic','change the topic','topic change','new topic','other topic','different topic','topic',
    'something else','something different','else','else something','talk else','talk something else','talk about something else',
    "let's talk about something else",'let us talk about something else',"let's talk something else"}

def control_intent(text):
    value=clean(text)
    value=re.sub(r'^(?:please[, ]+)|(?:[, ]+please)$','',value).strip(' ,')
    if value in SWITCH_TOPIC:return 'switch_topic'
    for topic,forms in {'color':{'color','colors',"let's talk about colors",'talk colors','talk about colors','i want to talk about colors'},
                        'food':{'food','foods',"let's talk about food",'talk food','talk about food','i want to talk about food'}}.items():
        if value in forms:return topic
    return None

def topic_target(dialogue,intent):
    if intent!='switch_topic':return intent
    old=dialogue.topic if dialogue.topic in CURRENT_TOPICS else getattr(dialogue,'last_topic',None)
    return ('food' if old=='color' else 'color') if old in CURRENT_TOPICS else CURRENT_TOPICS[dialogue.next_topic%2]

NAME_STOP={'admin','reset','cancel','hi','hello','hey','yes','yeah','yep','no','nope','maybe','nothing','unknown','skip','okay','ok','thanks','please','sorry',
    'again','name','my','your','me','you','i',"i'm","it's","that's","don't","can't","we're","you're",'am','is','are','not','or','and','friend','friends','sister','brother','mom','dad',
    'like','dislike','color','food','goodbye','bye','later','now','sure','right','correct','secret','say'}
DEPARTURES={'bye','goodbye','bye-bye','see you','see you later','see you soon','talk to you later','i have to go','i need to go','i want a break'}

def clear_child_name(text):
    """Extract one contextual name, without a name dictionary or ASR accuracy claim."""
    if not allowed(text):return None
    if control_intent(text) and len(clean(text).split())>1:return None
    value=text.strip().strip('.!? ')
    if OTHER.search(value) or UNCERTAIN.search(value):return None
    # Preserve explicit corrections; never register the rejected earlier name.
    correction=re.fullmatch(r"not (.+?),\s*(.+)",value,re.I)
    if correction:value=correction[2]
    else:value=re.sub(r'^(?:no|actually)[, ]+','',value,flags=re.I)
    prefix=re.match(r"^(?:my name is|i am|i'm|you can call me|call me|me|name)\s+",value,re.I)
    if prefix:value=value[prefix.end():]
    value=re.sub(r'\s+name$','',value,flags=re.I).strip()
    if not 1<len(value)<=40 or not re.fullmatch(r"[A-Za-z]+(?:['-][A-Za-z]+)*(?: [A-Za-z]+(?:['-][A-Za-z]+)*){0,2}",value):return None
    parts={p.casefold() for p in value.split()}
    # A bare Dolly may be an echo of the introduction. Explicit self-identification
    # still allows a child who really uses that name.
    if parts&NAME_STOP or (value.casefold()=='dolly' and not prefix):return None
    return value.title() if value.islower() else value

def omitted_dislike(text):
    """A bounded omitted-object answer; callers supply the current preference question."""
    key=clean(text)
    if not allowed(text) or UNCERTAIN.search(key) or OTHER.search(key):return False
    return bool(re.fullmatch(r"(?:no[, ]+)?(?:i )?(?:don't like|do not like|not like|like not)(?: (?:it|this|that))?(?: anymore)?",key))


def contextual_dislike(dialogue,text):
    # Never infer an unnamed target in a reason, open choice, name or restart question.
    if dialogue.topic not in CURRENT_TOPICS or not dialogue.item or dialogue.pending_preference:return False
    if dialogue.stage not in {'still','related','far','color_compare','color_change_confirm','food_compare'}:return False
    return omitted_dislike(text)


def binary_answer(text,target,topic='color'):
    key=clean(text)
    if not allowed(text) or UNCERTAIN.search(key) or OTHER.search(key):return None
    if re.search(r'\byes\b',key) and re.search(r'\bno\b',key):return None
    if key in YES:return True
    if key in NO:return False
    if target and omitted_dislike(text):return False
    hits={item for _,_,item in mentions(topic,text)}
    if hits!={target} or key.endswith(' not'):return None
    if NEGATIVE.search(key):return False
    if POSITIVE.search(key):return True
    return None

class CurrentDialogue(EnglishDialogue):
    def __init__(self,*args,color_rng=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.color_rng=color_rng or random.SystemRandom()
        self.color_likes={}
        self.preference_history=[]
        self.comparison_current=None
        self.pending_color=None
        self.doll='Dolly'

    def normalize_profile(self):
        self.doll='Dolly'
        self.setup=2 if self.child else 0
        if not isinstance(self.color_likes,dict):self.color_likes={}
        if not isinstance(self.preference_history,list):self.preference_history=[]
        current=self.preferences.get('color')
        if current in COLORS:self.color_likes.setdefault(current,True)
        if not isinstance(self.next_topic,int) or self.next_topic not in range(len(CURRENT_TOPICS)):self.next_topic=0

    def begin(self):
        self.normalize_profile()
        if not self.child:return self.ask('child_name',"Hi! I'm Dolly. What's your name?")
        result=self.start_next_topic(prefix=f'Hi, {self.child}!')
        result['lines']=[' '.join(result['lines'])]
        return result

    def close(self,reaction='',**details):
        self.pending_color=None;self.comparison_current=None
        return super().close(reaction,**details)

    def remember_color(self,color,source,reject_previous=False):
        previous=self.preferences.get('color')
        if reject_previous and previous and previous!=color:self.color_likes[previous]=False
        self.preferences['color']=color;self.color_likes[color]=True
        self.preference_history.append(dict(topic='color',previous=previous,target=color,source=source,reject_previous=reject_previous))

    def reject_compared_color(self,source):
        target=self.item
        self.color_likes[target]=False
        self.preference_history.append(dict(previous=self.preferences.get('color'),target=target,
            topic='color',source=source,preference='dislike',favorite_changed=False,reject_previous=False))
        self.comparison_current=None
        return self.ask('related_no_reason',f"Why don't you like {target}?")

    def ask_color_comparison(self):
        current=self.preferences.get('color')
        if current not in COLORS:
            return self.ask('pick',"What's your favorite color?")
        choices=[color for color in COLORS if color!=current]
        self.comparison_current=current
        self.item=self.color_rng.choice(choices)
        return self.ask('color_compare',f'Do you like {self.item} too?')

    def start_topic(self,key,prefix=''):
        if key not in CURRENT_TOPICS:return self.choose(prefix='We can talk about food or colors.')
        self.pending_color=None;self.comparison_current=None;self.pending_preference=None
        return super().start_topic(key,prefix)

    def start_next_topic(self,prefix=''):
        index=self.next_topic if self.next_topic in range(len(CURRENT_TOPICS)) else 0
        self.next_topic=(index+1)%len(CURRENT_TOPICS)
        return self.start_topic(CURRENT_TOPICS[index],prefix)

    def choose(self,excluded=None,prefix=''):
        self.pending_color=None;self.comparison_current=None;self.pending_preference=None;self.excluded=None
        return self.ask('choose','Food or colors?',prefix)

    def handle(self,text,react):
        key=clean(text);command=name_command(text,self.doll or 'Dolly')
        if self.stage not in {'idle','resting'} and (key in DEPARTURES or command=='stop'):
            return self.close()
        if self.stage in {'child_name','doll_name','confirm_name'}:
            if command=='start':return self.begin()
            if re.fullmatch(r"(?:what'?s|what is) your name|who are you|your name is .+|can i call you .+",key):
                return self.ask('child_name',"I'm Dolly. What's your name?")
            name=clear_child_name(text)
            if not name:return self.ask('child_name','What is your name?')
            self.child=name;self.doll='Dolly';self.setup=2;self.pending_name='';self.pending_preference=None
            result=self.start_topic('color',f'Nice to meet you, {name}!')
            result['lines']=[' '.join(result['lines'])]
            return result
        if self.setup==2 and self.stage not in {'idle','resting'}:
            control=control_intent(text)
            if control=='switch_topic':return self.choose()
            if control in CURRENT_TOPICS:return self.start_topic(control)
            if key in {'play','toys','games','games and toys','toys and games'}:
                return self.choose(prefix='We can talk about food or colors.')
        if self.topic=='color' and self.stage in {'related','far'} and not self.pending_preference:
            if binary_answer(text,self.item) is False:
                return self.reject_compared_color(self.stage+'_no')
        if self.stage in {'color_compare','color_change_confirm'}:
            if key in {'again','again please','repeat please','say it again'}:return self.result(self.question)
            if key in {'what does that mean','what does this mean','what does it mean',"i don't understand",'i do not understand','what does too mean'}:
                return self.result(f'Tell me if you like {self.item} too.',self.question)
            if key in {'change topic','change the topic','talk about something else'}:
                self.pending_color=None;self.comparison_current=None
                return self.choose(self.topic)
            answer=binary_answer(text,self.item)
            if answer is None:return self.result('Please say yes or no.',self.question)
            if self.stage=='color_change_confirm':
                if not answer:
                    self.pending_color=None;self.item=self.preferences.get('color','')
                    return self.ask('still',f'Do you still like {self.item}?')
                self.remember_color(self.item,'explicit_new_color_confirmation',reject_previous=True)
                self.pending_color=None
                return self.ask_color_comparison()
            old=self.comparison_current
            if self.preferences.get('color')!=old:
                return self.start_topic('color')
            if not answer:return self.reject_compared_color('comparison_no')
            self.remember_color(self.item,'comparison_yes')
            self.comparison_current=None
            return self.ask('reason',f'Why do you like {self.item}?')
        if self.stage=='still' and self.topic=='color' and not self.pending_preference:
            current=self.preferences.get('color')
            hits={item for _,_,item in mentions('color',text)}
            if key.startswith('no,') or key.startswith('no '):
                suffix=re.sub(r'^no[, ]+','',key)
                mentioned=self.select_item(suffix)
                if mentioned and mentioned!=current:
                    if POSITIVE.search(suffix):
                        self.remember_color(mentioned,'explicit_replacement',reject_previous=True);self.item=mentioned
                        return self.ask('reason',f'Why do you like {mentioned}?')
                    self.pending_color=mentioned;self.item=mentioned
                    return self.ask('color_change_confirm',f'Do you like {mentioned} now?')
            answer=binary_answer(text,current) if current else None
            if answer is True:
                self.remember_color(current,'still_yes')
                return self.ask_color_comparison()
            if answer is None:
                controls={'again','again please','repeat please','say it again','change topic','change the topic','talk about something else',
                    'i like','like',"i don't like",'i do not like','not like','it like'}
                if key not in controls and not key.startswith('what does') and command is None:
                    return self.result('Please say yes or no.',self.question)
        return super().handle(text,react)
