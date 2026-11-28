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
        self.last_shape_at=None;self.uncertain_since=None

    def _cancel(self,reason):
        self.reset();return None,0,reason

    def update(self,hands,width,height,at,ready):
        samples=[describe_pair_hand(h,width,height) for h in hands]
        had_candidate=self.since is not None or self.phase!='IDLE'
        if len(samples)!=2 or any(h is None for h in samples):
            return self._cancel('CLAP_HAND_SIZE' if had_candidate else '')
        left,right=sorted(samples,key=lambda h:h.center[0])
        key=(left.hand_id,right.hand_id)
        # Center displacement is measured in the image plane. Normalizing it
        # with inferred 3D palm depth overstates the needed visible gap when
        # fists tilt toward the camera. Pinch/pose evidence still uses 3D.
        size=(left.image_size+right.image_size)/2
        separation=right.center[0]-left.center[0]
        if not ready:
            return self._cancel('CLAP_NOT_READY' if all(h.fist for h in samples) else '')
        if self.key is not None and key!=self.key:
            return self._cancel('CLAP_TRACK_CHANGED' if had_candidate else '')
        self.key=key
        if not all(h.fist for h in samples):
            if had_candidate and all(h.fist_borderline for h in samples):
                if self.uncertain_since is None:self.uncertain_since=at
                if at-self.uncertain_since<=80:return None,0,'CLAP_POSE_BRIEF'
            return self._cancel('CLAP_POSE_LOST' if had_candidate else '')
        if self.uncertain_since is not None:
            if at-self.uncertain_since>80:return self._cancel('CLAP_POSE_LOST')
            if self.phase=='IDLE' and self.since is not None:
                self.since+=at-self.last_shape_at  # Exclude uncertain preparation time.
            self.uncertain_since=None
        self.last_shape_at=at
        if abs(left.center[1]-right.center[1])>.8*size:return self._cancel('CLAP_HEIGHT')
        if max(left.image_size,right.image_size)>1.8*min(left.image_size,right.image_size):return self._cancel('CLAP_DEPTH')
        centers=(left.center,right.center)
        if self.phase=='IDLE':
            if separation<2*size:
                self.since=None;return None,0,'CLAP_TOO_CLOSE'
            if self.since is None or any(distance(a,b)>.25*size for a,b in zip(centers,self.origin)):
                self.since=at;self.origin=centers
            progress=min(1,(at-self.since)/180)
            if progress==1:
                self.phase='ARMED';self.scale=size;self.origin=centers;self.apart_at=at
            return None,progress,'CLAP_APART' if progress==1 else 'CLAP_HOLD'
        if not .65*self.scale<=size<=1.45*self.scale:
            return self._cancel('CLAP_DEPTH')
        inward=(left.center[0]-self.origin[0][0],self.origin[1][0]-right.center[0])
        if self.phase=='ARMED':
            if max(inward)>.08*self.scale:
                if not ready:
                    return self._cancel('CLAP_NOT_READY')
                self.phase='CLOSING';self.started=self.apart_at;self.previous=separation
            elif max(abs(v) for v in inward)>.4*self.scale:
                return self._cancel('CLAP_REVERSED')
            else:
                self.apart_at=at
                return None,1,'CLAP_APART'
        if self.phase=='CLOSING':
            if at-self.started>1200:return self._cancel('CLAP_CLOSE_TIMEOUT')
            if separation>self.previous+.35*self.scale:return self._cancel('CLAP_NOT_NEAR')
            self.previous=min(self.previous,separation)
            # Fists can touch at the knuckles without their palm centers
            # overlapping. Do not require an occluding palm-to-palm collision.
            if separation<=1.35*self.scale and min(inward)>=.30*self.scale:
                if at-self.started<100:
                    return self._cancel('CLAP_TOO_FAST')
                self.phase='CONTACT';self.contact_at=at
                return None,.8,'CLAP_REOPEN'
            return None,.5,'CLAP_CLOSING'
        if at-self.contact_at>900:return self._cancel('CLAP_REOPEN_TIMEOUT')
        if separation>=1.8*self.scale:
            self.reset()
            return Gesture.CLAP,1,'CLAP_CONFIRMED'
        return None,.8,'CLAP_REOPEN'
