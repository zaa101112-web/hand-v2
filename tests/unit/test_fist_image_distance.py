"""V2-T44: visible spacing must not depend on inferred palm depth."""
from dataclasses import replace
import math

import pytest

from hand_v2.domain.features import distance
from hand_v2.domain.models import Gesture, Landmark
from hand_v2.domain.pair_geometry import describe_pair_hand
from hand_v2.domain.recognition import GestureRecognizer
from hand_v2.domain.tracking import HandIdentityTracker
from tests.unit.test_fist_close_reliability import model_fists


def projected_fists(at, separation, turn=70):
    """Rigidly turn model fists, then place them in visible palm-size units.

    Preserves 3D joint angles. This is authored geometry, not human replay.
    """
    frame=model_fists(at,0)
    rotated=[]
    for side,hand in zip((-1,1),frame.hands):
        points=[(v.x*640,v.y*480,v.z*640) for v in hand.landmarks]
        center=tuple(sum(points[i][axis] for i in (0,5,9,13,17))/5 for axis in range(3))
        c=math.cos(math.radians(side*turn));s=math.sin(math.radians(side*turn))
        turned=[(x-center[0],(y-center[1])*c+(z-center[2])*s,
                 -(y-center[1])*s+(z-center[2])*c) for x,y,z in points]
        size=max(distance(turned[a][:2],turned[b][:2]) for a,b in ((5,17),(0,9)))
        rotated.append((hand,turned,size))
    size=sum(item[2] for item in rotated)/2
    hands=[]
    for side,(hand,points,_) in zip((-1,1),rotated):
        hands.append(replace(hand,landmarks=tuple(
            Landmark((320+side*separation*size/2+x)/640,(240+y)/480,(z-points[0][2])/640)
            for x,y,z in points)))
    return replace(frame,hands=tuple(hands))


def projected_bump(turn=70,interval=50):
    for t in range(0,2051,interval):
        sep=2.2 if t<=300 else 2.2-min(1,(t-300)/900) if t<=1200 else 1.2+min(1,(t-1200)/650)
        yield projected_fists(1000+t,sep,turn)


@pytest.mark.parametrize('turn',[60,70,80,-60,-70])
@pytest.mark.parametrize('interval',[33,66])
def test_visible_apart_close_reopen_works_with_foreshortened_fists(turn,interval):
    recognizer=GestureRecognizer();tracker=HandIdentityTracker();events=[]
    for frame in projected_bump(turn,interval):
        assert all(describe_pair_hand(h,640,480).fist for h in frame.hands)
        frame=replace(frame,hands=tracker.update(frame.hands,640,480))
        result=recognizer.process(frame,True)
        if result.gesture:events.append(result.gesture)
    assert events==[Gesture.CLAP]


@pytest.mark.parametrize('separation',[1.3,2.2,4.0])
def test_unarmed_fists_prompt_open_hand_before_spacing_or_movement(separation):
    recognizer=GestureRecognizer()
    for at in range(1000,1401,50):
        result=recognizer.process(projected_fists(at,separation),True,ready=False)
        assert result.gesture is None
        assert result.reason=='CLAP_NOT_READY'
        assert '펼쳐' in result.candidate
    fresh=recognizer.process(projected_fists(1450,3),True,ready=True)
    assert fresh.reason=='CLAP_HOLD' and fresh.progress==0


def test_visible_too_close_fists_still_cannot_prepare():
    recognizer=GestureRecognizer()
    for at in range(1000,1501,50):
        result=recognizer.process(projected_fists(at,1.5),True)
        assert result.reason=='CLAP_TOO_CLOSE' and result.gesture is None


def test_projected_geometry_reaches_ctrl_w_once():
    from tests.integration.test_two_hand_commands import prepared,send
    runtime,vision=prepared()
    send(runtime,vision,[replace(f,frame_id=f.frame_id+900,captured_at_ms=f.captured_at_ms+900)
                         for f in projected_bump()])
    assert runtime.keyboard.sent_chords==[('CTRL','W')]
    assert not runtime.controller.state.ready
