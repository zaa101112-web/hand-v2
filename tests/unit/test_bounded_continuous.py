"""ADR-20 / V2-T45: an explicit fist session permits at most three commands."""
from dataclasses import replace

import pytest

from hand_v2.domain.models import Activation, Gesture, Mode
from tests.hand_samples import sample_frame
from tests.unit.test_controller import make_app, event
from tests.unit.test_vision_control import rig, feed
from tests.unit.test_extended_recognition import zoom_frame


def start(r,v):
    feed(r,v,'FIST',1000,2500)
    assert r.controller.state.burst_remaining==3
    assert r.controller.state.activation==Activation.ACTIVE


def swipe_series(pose='INDEX',interval=50):
    # Distinct alternating movements separated by a stationary endpoint.
    # No OPEN and no gesture-event injection.
    offset=0
    for i in range(4):
        at=2550+i*1400
        for t in range(0,1400,interval):
            delta=min(1,max(0,t-350)/500)*(.25 if i%2==0 else -.25)
            yield sample_frame(at+t,pose,offset+delta)
        offset+=.25 if i%2==0 else -.25


def send(r,v,frames):
    for f in frames:
        r.scheduler.advance_to(f.captured_at_ms);v.accept(f);r.controller.flush_executor()


@pytest.mark.parametrize('pose,chords',[
    ('INDEX',[('ALT','LEFT'),('ALT','RIGHT'),('ALT','LEFT')]),
    ('V',[('CTRL','SHIFT','TAB'),('CTRL','TAB'),('CTRL','SHIFT','TAB')])])
@pytest.mark.parametrize('interval',[33,50,66])
def test_fist_starts_exactly_three_distinct_swipes_without_open(pose,chords,interval):
    r,v=rig();start(r,v);send(r,v,swipe_series(pose,interval))
    assert r.keyboard.sent_chords==chords
    assert r.controller.state.burst_remaining==0
    assert not r.controller.state.ready
    feed(r,v,'OPEN',8200,8500)
    assert r.controller.state.ready  # ordinary mode survives the three-command session


def test_holding_entry_fist_does_not_repeat_or_reopen_tab():
    r,v=rig();start(r,v);feed(r,v,'FIST',2550,5500)
    feed(r,v,'OPEN',5550,5900)
    assert r.controller.state.burst_remaining==3
    assert r.keyboard.sent_chords==[]


def test_short_fist_still_restores_and_v_still_starts_ordinary_mode():
    r,v=rig();feed(r,v,'V',1000,1600);feed(r,v,'OPEN',1650,1900)
    feed(r,v,'FIST',1950,2250);feed(r,v,'OPEN',2300,2600)
    assert r.keyboard.sent_chords==[('CTRL','SHIFT','T')]
    assert r.controller.state.burst_remaining==0


def test_moving_fist_cannot_start_session():
    r,v=rig();feed(r,v,'FIST',1000,3500,lambda t:.2*t/2500)
    assert r.controller.state.burst_remaining==0
    assert r.controller.state.activation==Activation.WAITING


def test_two_fists_cannot_start_session():
    from tests.unit.test_fist_image_distance import projected_fists
    r,v=rig();send(r,v,(projected_fists(t,2.2) for t in range(1000,3001,50)))
    assert r.controller.state.burst_remaining==0
    assert r.keyboard.sent_chords==[]


def test_continuous_zoom_needs_new_displacement_and_stops_after_three():
    r,v=rig();start(r,v)
    frames=[]
    for at,sep in ((2550,.34),(3550,.45),(4550,.60),(5550,.80),(6550,1.05)):
        frames.extend(zoom_frame(at+t,sep) for t in range(0,1000,50))
    send(r,v,frames)
    assert r.keyboard.sent_chords==[('CTRL','ADD')]*3
    assert r.controller.state.burst_remaining==0


def test_stationary_pose_never_uses_the_command_budget():
    r,v=rig();start(r,v);feed(r,v,'INDEX',2550,6000)
    assert not r.keyboard.sent_chords and r.controller.state.burst_remaining==3


@pytest.mark.parametrize('change',['stop','lost','target','mode','dialog','settings','timeout','camera'])
def test_session_is_cancelled_at_context_boundaries(change):
    r,v=rig();start(r,v);c=r.controller
    if change=='stop':feed(r,v,'THREE',2550,2900)
    elif change=='lost':
        send(r,v,[replace(sample_frame(t),hands=()) for t in range(2550,2801,50)])
    elif change=='target':r.foreground.set_chrome(99);c.refresh_target()
    elif change=='mode':c.set_mode(Mode.IMAGE)
    elif change=='dialog':c.set_dialog_lock(True)
    elif change=='settings':c.settings_changed()
    elif change=='camera':c.begin_camera(2)
    else:r.scheduler.advance_to(14500);c.tick()
    assert c.state.burst_remaining==0 and not c.state.ready
    assert r.keyboard.sent_chords==[]


def test_session_cannot_be_refilled_midway_or_started_under_a_block():
    c,clock,scheduler,kb,fg=make_app()
    assert c.start_burst()
    c.neutral(True);scheduler.advance_to(1200)
    c.handle(event(c,clock));c.flush_executor()
    assert c.state.burst_remaining==2
    assert not c.start_burst() and c.state.burst_remaining==2
    c.block('CAMERA_UNAVAILABLE')
    assert not c.start_burst() and c.state.burst_remaining==0


@pytest.mark.parametrize('gesture',[Gesture.CLAP,Gesture.FIST_OPEN,Gesture.THUMB,Gesture.FRAME,Gesture.CIRCLE])
def test_nonrepeatable_command_ends_session_and_uses_ordinary_policy(gesture):
    c,clock,scheduler,kb,fg=make_app();c.start_burst()
    c.neutral(True);scheduler.advance_to(1200)
    c.handle(event(c,clock,gesture))
    assert c.state.burst_remaining==0


def test_start_fist_at_1499_ms_is_not_enough():
    r,v=rig();feed(r,v,'FIST',1000,2450)
    send(r,v,[sample_frame(2499,'FIST')])
    assert r.controller.state.burst_remaining==0
    send(r,v,[sample_frame(2500,'FIST')])
    assert r.controller.state.burst_remaining==3


def test_mixed_moves_share_one_budget():
    r,v=rig();start(r,v)
    frames=list(swipe_series())
    frames=[sample_frame(f.captured_at_ms,'V' if 3950<=f.captured_at_ms<5350 else 'INDEX',
                        f.hands[0].landmarks[0].x-.5) for f in frames]
    send(r,v,frames)
    assert r.keyboard.sent_chords==[('ALT','LEFT'),('CTRL','TAB'),('ALT','LEFT')]


def test_continuous_zoom_out_holds_do_not_create_ema_reversals():
    r,v=rig();start(r,v)
    for at,sep in ((2550,.9),(3550,.7),(4550,.54),(5550,.41),(6550,.3)):
        send(r,v,[zoom_frame(at+t,sep) for t in range(0,1000,50)])
    assert r.keyboard.sent_chords==[('CTRL','SUBTRACT')]*3


@pytest.mark.parametrize('kind',['failed','blocked','target_after_queue'])
def test_output_failure_or_target_change_cannot_leave_a_repeat_session(kind):
    from hand_v2.domain.models import Status
    c,clock,scheduler,kb,fg=make_app();c.start_burst()
    c.neutral(True);scheduler.advance_to(1200)
    c.handle(event(c,clock))
    if kind=='target_after_queue':fg.set_other()
    else:kb.next_status=Status.FAILED if kind=='failed' else Status.BLOCKED
    c.flush_executor()
    assert c.state.burst_remaining==0 and not c.state.ready
    assert not kb.sent_chords


def test_long_fist_samples_cannot_bridge_camera_gaps_or_changed_hand_id():
    r,v=rig();feed(r,v,'FIST',1000,2300)
    send(r,v,[sample_frame(2450,'FIST')])
    assert r.controller.state.burst_remaining==0
    send(r,v,[sample_frame(t,'FIST',hand_id='other') for t in range(2500,3901,50)])
    assert r.controller.state.burst_remaining==0


@pytest.mark.parametrize('turn',[0,60,80])
def test_model_derived_fist_tilt_can_start_once(turn):
    from tests.unit.test_fist_image_distance import projected_fists
    r,v=rig()
    send(r,v,[replace(f,hands=f.hands[:1]) for f in
              (projected_fists(t,2.2,turn) for t in range(1000,2801,50))])
    assert r.controller.state.burst_remaining==3
    assert not r.keyboard.sent_chords
