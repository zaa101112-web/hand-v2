from dataclasses import replace
import pytest
from hand_v2.domain.models import Gesture,Action,Mode
from hand_v2.domain.mapping import action_for,chord_for
from hand_v2.domain.recognition import GestureRecognizer
from tests.clap_samples import clap_frame,clap_sequence
from tests.unit.test_extended_recognition import events,zoom_frame


@pytest.mark.parametrize('interval',[33,50,66,90])
@pytest.mark.parametrize('edge',[False,True])
def test_fists_approach_contact_separate_emits_one_clap(interval,edge):
    r=GestureRecognizer()
    output=[r.process(f,True) for f in clap_sequence(interval=interval,edge=edge)]
    assert events(output)==[Gesture.CLAP]
    assert len(next(x for x in output if x.gesture).hand_ids)==2


def test_clap_is_browser_only_ctrl_w():
    assert action_for(Mode.BROWSER,Gesture.CLAP)==Action.CLOSE_TAB
    assert chord_for(Action.CLOSE_TAB)==('CTRL','W')
    for mode in (Mode.IMAGE,Mode.CAPTURE):assert action_for(mode,Gesture.CLAP) is None


@pytest.mark.parametrize('kind',['still_apart','still_near','prayer','one_moves','vertical','open_palms','pinch','inactive','not_ready','loss','changed_id','gap','no_reopen','slow'])
def test_non_claps_never_close_tabs(kind):
    r=GestureRecognizer();out=[]
    for f in clap_sequence():
        t=f.captured_at_ms-1000
        if kind=='still_apart':f=clap_frame(f.captured_at_ms)
        if kind=='still_near':f=clap_frame(f.captured_at_ms,.1)
        if kind=='prayer':f=clap_frame(f.captured_at_ms,.1 if t<600 else .44)
        if kind=='one_moves':
            fixed=clap_frame(f.captured_at_ms).hands[0]
            # Right hand reaches the fixed left hand; one-hand motion is insufficient.
            moving=clap_frame(f.captured_at_ms,.44 if t<=250 else max(-.24,.44-(t-250)/300*.68)).hands[1]
            f=replace(f,hands=(fixed,moving))
        if kind=='vertical':f=clap_frame(f.captured_at_ms,.44 if t<300 else .1,vertical=.35)
        if kind=='open_palms':f=clap_frame(f.captured_at_ms,.44 if t<300 else .1,pose='OPEN')
        if kind=='pinch':f=zoom_frame(f.captured_at_ms,.50 if t<300 else .38)
        if kind=='loss' and t==500:f=replace(f,hands=())
        if kind=='changed_id' and t>=500:f=replace(f,hands=(replace(f.hands[0],hand_id='replacement'),f.hands[1]))
        if kind=='gap' and 400<=t<600:continue
        if kind=='no_reopen' and t>=550:f=clap_frame(f.captured_at_ms,.1)
        if kind=='slow':f=clap_frame(f.captured_at_ms,.44-t/1100*.34)
        out.append(r.process(f,kind!='inactive',ready=kind!='not_ready'))
    assert Gesture.CLAP not in events(out)


def test_pair_input_order_does_not_change_clap():
    r=GestureRecognizer()
    assert events([r.process(replace(f,hands=tuple(reversed(f.hands))) if i%2 else f,True)
                   for i,f in enumerate(clap_sequence())])==[Gesture.CLAP]


def test_late_ready_cannot_authorize_existing_clap():
    r=GestureRecognizer()
    assert not events([r.process(f,True,ready=f.captured_at_ms>=1500) for f in clap_sequence()])


def test_stopped_clap_is_not_resumed():
    from tests.hand_samples import sample_hand
    r=GestureRecognizer();out=[]
    for f in clap_sequence():
        if 1450<=f.captured_at_ms<=1800:f=replace(f,hands=(sample_hand('THREE'),))
        out.append(r.process(f,True))
    assert events(out)==[Gesture.STOP]


@pytest.mark.parametrize('kind',['translation','crossing','teleport','depth_jump','open_finger_pinch'])
def test_ambiguous_pair_motion_cannot_close_tab(kind):
    r=GestureRecognizer();out=[]
    for f in clap_sequence():
        t=f.captured_at_ms-1000
        if kind=='translation':f=clap_frame(f.captured_at_ms,offset=max(0,t-250)/2000)
        if kind=='crossing' and t>=500:
            f=replace(f,hands=(replace(f.hands[0],hand_id='right'),replace(f.hands[1],hand_id='left')))
        if kind=='teleport':f=clap_frame(f.captured_at_ms,.44 if t<300 or t>400 else .1)
        if kind=='depth_jump' and t>=400:
            f=replace(f,hands=tuple(replace(h,landmarks=tuple(replace(p,x=.5+(p.x-.5)*1.8,y=.5+(p.y-.5)*1.8) for p in h.landmarks)) for h in f.hands))
        if kind=='open_finger_pinch':
            f=clap_frame(f.captured_at_ms,pose='OPEN')
            hands=[]
            for h in f.hands:
                points=list(h.landmarks);points[4]=points[8];hands.append(replace(h,landmarks=tuple(points)))
            f=replace(f,hands=tuple(hands))
        out.append(r.process(f,True))
    assert Gesture.CLAP not in events(out)
