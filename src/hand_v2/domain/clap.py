"""G15: two closed fists approach and separate. No audio or OS dependencies."""
from .features import distance
from .models import Gesture
from .pair_geometry import describe_pair_hand


class FistBumpRecognizer:
    """Apart/stable -> both approach -> near -> reopen, emitting once per cycle."""
    def __init__(self):self.reset()

    def reset(self):
        self.key=None;self.phase='IDLE';self.since=None;self.origin=None
        self.started=None;self.contact_at=None;self.scale=None;self.previous=None;self.apart_at=None

    def update(self,hands,width,height,at,ready):
        samples=[describe_pair_hand(h,width,height) for h in hands]
        if len(samples)!=2 or any(h is None or not h.fist for h in samples):
            self.reset();return None,0,''
        left,right=sorted(samples,key=lambda h:h.center[0])
        key=(left.hand_id,right.hand_id)
        size=(left.size+right.size)/2
        separation=right.center[0]-left.center[0]
        if key!=self.key:self.reset();self.key=key
        if abs(left.center[1]-right.center[1])>.8*size or max(left.size,right.size)>1.8*min(left.size,right.size):
            self.reset();return None,0,''
        centers=(left.center,right.center)
        if self.phase=='IDLE':
            if separation<2.5*size:
                self.since=None;return None,0,''
            if self.since is None or any(distance(a,b)>.25*size for a,b in zip(centers,self.origin)):
                self.since=at;self.origin=centers
            progress=min(1,(at-self.since)/180)
            if progress==1:
                self.phase='ARMED';self.scale=size;self.origin=centers;self.apart_at=at
            return None,progress,'CLAP_APART'
        if not .65*self.scale<=size<=1.45*self.scale:
            self.reset();return None,0,''
        inward=(left.center[0]-self.origin[0][0],self.origin[1][0]-right.center[0])
        if self.phase=='ARMED':
            if max(inward)>.20*self.scale:
                if not ready:
                    self.reset();return None,0,'CLAP_NOT_READY'
                self.phase='CLOSING';self.started=self.apart_at;self.previous=separation
            elif max(abs(v) for v in inward)>.4*self.scale:
                self.reset();return None,0,''
            else:
                self.apart_at=at
                return None,1,'CLAP_APART'
        if self.phase=='CLOSING':
            if at-self.started>650 or separation>self.previous+.35*self.scale:
                self.reset();return None,0,''
            self.previous=min(self.previous,separation)
            # Fists can touch at the knuckles without their palm centers
            # overlapping. Do not require an occluding palm-to-palm collision.
            if separation<=1.35*self.scale and min(inward)>=.45*self.scale:
                if at-self.started<100:
                    self.reset();return None,0,''
                self.phase='CONTACT';self.contact_at=at
            return None,.5,'CLAP_CLOSING'
        if at-self.contact_at>500:
            self.reset();return None,0,''
        if separation>=1.8*self.scale:
            self.reset()
            return Gesture.CLAP,1,'CLAP_CONFIRMED'
        return None,.8,'CLAP_REOPEN'
