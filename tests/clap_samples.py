"""Synthetic geometry only: these samples do not measure human accuracy."""
from dataclasses import replace
from tests.hand_samples import sample_hand
from hand_v2.domain.models import TrackingFrame


def clap_frame(at, separation=.44, *, offset=0, vertical=0, edge=False, pose='OPEN', ids=('left','right'), reverse=False):
    hands=[]
    for index, hand_id in enumerate(ids):
        hand=sample_hand(pose,hand_id,scale=.65)
        # Mirror the right hand; compress palm width for a camera side view.
        points=tuple(replace(p,x=.5+offset+(-1 if index==0 else 1)*separation/2+
                             (p.x-.5)*(1 if index==0 else -1)*(.18 if edge else 1),
                             y=p.y+(vertical if index else 0)) for p in hand.landmarks)
        hands.append(replace(hand,landmarks=points))
    return TrackingFrame(at,at,1,640,480,tuple(reversed(hands)) if reverse else tuple(hands))


def clap_sequence(start=1000, interval=50, **kwargs):
    for t in range(0,1101,interval):
        separation=.44 if t<=250 else .44-(t-250)/300*.34 if t<=550 else .10+(t-550)/250*.34 if t<=800 else .44
        yield clap_frame(start+t,separation,**kwargs)
