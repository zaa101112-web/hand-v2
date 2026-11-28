"""V2-T43. Model-derived poses on authored paths; not a human success-rate test."""
import json
from dataclasses import replace
from pathlib import Path

import pytest

from hand_v2.domain.features import distance
from hand_v2.domain.models import Gesture, Hand, Landmark, TrackingFrame
from hand_v2.domain.recognition import GestureRecognizer
from hand_v2.domain.tracking import HandIdentityTracker
from tests.clap_samples import clap_frame, clap_sequence
from tests.unit.test_extended_recognition import events
from tests.unit.test_index_fold_regression import with_bent_finger


def model_fists(at, separation, offset=0, scale=70):
    sample=next(x for x in json.loads((Path(__file__).parents[1]/'fixtures/model_poses.json').read_text())['samples'] if x['sample']=='fist')
    raw=sample['hands'][0]['hand'];w,h=sample['size']
    p=[(v['x']*w,v['y']*h,v['z']*w) for v in raw['landmarks']]
    size=max(distance(p[5],p[17]),distance(p[0],p[9]))
    center=tuple(sum(p[i][axis] for i in (0,5,9,13,17))/5 for axis in (0,1))
    hands=[]
    for side in (-1,1):
        points=tuple(Landmark((320+offset+side*separation*scale/2+side*(v[0]-center[0])*scale/size)/640,
                              (240+(v[1]-center[1])*scale/size)/480,v[2]*scale/size/640) for v in p)
        hands.append(Hand(str(side),'UNKNOWN',points))
    return TrackingFrame(at,at,1,640,480,tuple(hands))


def deliberate_bump(close_ms=900,reopen_ms=650,apart=2.2,interval=50):
    for t in range(0,300+close_ms+reopen_ms+201,interval):
        sep=apart if t<=300 else apart-(apart-1.2)*min(1,(t-300)/close_ms) if t<=300+close_ms else 1.2+(apart-1.2)*min(1,(t-300-close_ms)/reopen_ms)
        yield model_fists(1000+t,sep)


@pytest.mark.parametrize('interval',[33,50,66,90])
def test_deliberate_model_fist_bump_with_moderate_start_spacing(interval):
    r=GestureRecognizer();tracker=HandIdentityTracker();out=[]
    for f in deliberate_bump(interval=interval):
        out.append(r.process(replace(f,hands=tracker.update(f.hands,640,480)),True))
    assert events(out)==[Gesture.CLAP]


def test_prepare_label_only_invites_movement_after_stable_hold():
    r=GestureRecognizer()
    early=r.process(model_fists(1000,2.2),True)
    assert early.reason=='CLAP_HOLD' and '멈' in early.candidate
    for at in (1050,1100,1150,1200):late=r.process(model_fists(at,2.2),True)
    assert late.reason=='CLAP_APART' and late.progress==1


def test_close_start_spacing_has_specific_feedback_instead_of_zoom_hint():
    r=GestureRecognizer()
    result=r.process(model_fists(1000,1.6),True)
    assert result.reason=='CLAP_TOO_CLOSE'
    assert '벌' in result.candidate


@pytest.mark.parametrize('t',[100,350,600])
def test_single_borderline_finger_frame_does_not_erase_the_sequence(t):
    r=GestureRecognizer();out=[]
    for f in clap_sequence():
        if f.captured_at_ms==1000+t:
            f=replace(f,hands=tuple(with_bent_finger(h,150,150) for h in f.hands))
        result=r.process(f,True)
        if f.captured_at_ms==1000+t:assert result.gesture is None
        out.append(result)
    assert events(out)==[Gesture.CLAP]


@pytest.mark.parametrize('kind',['long_uncertain','straight_index','no_prepare','late_ready','one_moves','stationary','loss','changed_id','gap','too_slow','no_reopen'])
def test_relaxed_bump_still_rejects_incomplete_or_ambiguous_paths(kind):
    r=GestureRecognizer();out=[]
    source=deliberate_bump(close_ms=1800 if kind=='too_slow' else 900)
    for f in source:
        t=f.captured_at_ms-1000
        if kind=='no_prepare' and t<350:continue
        if kind=='gap' and 650<=t<=800:continue
        if kind=='long_uncertain' and 500<=t<=650:
            f=replace(f,hands=tuple(with_bent_finger(h,150,150) for h in f.hands))
        if kind=='straight_index' and t==600:
            f=replace(f,hands=tuple(with_bent_finger(h,175,175,base=5) for h in f.hands))
        if kind=='stationary':f=model_fists(f.captured_at_ms,2.2)
        if kind=='one_moves':f=replace(f,hands=(model_fists(f.captured_at_ms,2.2).hands[0],f.hands[1]))
        if kind=='loss' and t==600:f=replace(f,hands=())
        if kind=='changed_id' and t>=600:f=replace(f,hands=(replace(f.hands[0],hand_id='new'),f.hands[1]))
        if kind=='no_reopen' and t>=1200:f=model_fists(f.captured_at_ms,1.2)
        out.append(r.process(f,True,ready=kind!='late_ready' or t>=1200))
    assert not events(out)


def test_fast_stop_still_interrupts_bump():
    from tests.hand_samples import sample_frame
    r=GestureRecognizer();out=[]
    for f in deliberate_bump():
        if 1550<=f.captured_at_ms<=1950:f=sample_frame(f.captured_at_ms,'THREE')
        out.append(r.process(f,True))
    assert events(out)==[Gesture.STOP]


def test_deliberate_model_path_reaches_controller_once():
    from tests.integration.test_two_hand_commands import prepared, send
    runtime, vision=prepared()
    frames=[replace(f,frame_id=f.frame_id+900,captured_at_ms=f.captured_at_ms+900)
            for f in deliberate_bump()]
    send(runtime,vision,frames)
    assert runtime.keyboard.sent_chords==[('CTRL','W')]
    assert not runtime.controller.state.ready
