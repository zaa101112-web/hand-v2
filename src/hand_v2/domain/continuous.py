"""Explicit entry and a bounded command set; no clock or input side effects."""
from .features import distance
from .models import Action


CONTINUOUS_ACTIONS=frozenset((Action.BACK,Action.FORWARD,Action.PREV_TAB,Action.NEXT_TAB,
    Action.PAGE_UP,Action.PAGE_DOWN,Action.ZOOM_IN,Action.ZOOM_OUT,Action.PREV_IMAGE,Action.NEXT_IMAGE))


class LongFistRecognizer:
    def __init__(self):self.reset()

    def reset(self):
        self.key=None;self.anchor=None;self.since=None;self.claimed=False

    def update(self,features,at,enabled=True):
        if len(features)!=1 or features[0].pose!='FIST':
            self.reset();return False,0
        f=features[0]
        if f.hand_id!=self.key:
            self.reset();self.key=f.hand_id
        if self.claimed:return False,1
        if not enabled:
            self.anchor=None;self.since=None;return False,0
        if self.anchor is None or distance(f.center,self.anchor)>.025:
            self.anchor=f.center;self.since=at
        progress=min(1,(at-self.since)/1500)
        if progress==1:
            self.claimed=True;return True,progress
        return False,progress
