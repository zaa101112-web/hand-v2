"""ADR-21 / V2-T46: real-use timing failures, not human accuracy claims."""
from dataclasses import replace
import math

import pytest

from hand_v2.domain.models import Activation
from tests.hand_samples import sample_frame
from tests.unit.test_bounded_continuous import start, send, swipe_series
from tests.unit.test_controller import make_app, event
from tests.unit.test_vision_control import rig, feed


@pytest.mark.parametrize('pose', ['INDEX', 'V'])
@pytest.mark.parametrize('jitter', [False, True])
def test_one_observed_pause_is_enough_to_prepare(pose, jitter):
    r,v=rig();start(r,v)
    # 200ms observed pause; a second 180ms wait must not be added.
    send(r,v,[sample_frame(t,pose,.009*math.sin((t-2550)*math.pi/200) if jitter else 0)
              for t in range(2550,2751,50)])
    assert r.controller.state.ready
    assert r.controller.state.burst_remaining==3 and not r.keyboard.sent_chords


def test_slow_drift_is_not_a_preparation_pause():
    r,v=rig();start(r,v)
    feed(r,v,'INDEX',2550,3350,lambda t:.12*t/800)
    assert not r.controller.state.ready and not r.keyboard.sent_chords


def test_first_command_after_ten_seconds_does_not_expire_the_other_two():
    r,v=rig();start(r,v);feed(r,v,'INDEX',2550,12000)
    send(r,v,[replace(f,frame_id=f.frame_id+9500,captured_at_ms=f.captured_at_ms+9500)
              for f in swipe_series()])
    assert r.keyboard.sent_chords==[('ALT','LEFT'),('ALT','RIGHT'),('ALT','LEFT')]
    assert r.controller.state.burst_remaining==0


def test_approved_command_refreshes_idle_timeout_but_rejected_command_does_not():
    c,clock,scheduler,kb,fg=make_app();c.start_burst()
    scheduler.advance_to(11000);c.neutral(True);scheduler.advance_to(11200)
    c.handle(event(c,clock));c.flush_executor()
    assert c.state.burst_deadline_ms==23200 and c.state.burst_remaining==2
    scheduler.advance_to(12000);c.handle(event(c,clock,id='not-prepared'))
    assert c.state.burst_deadline_ms==23200 and c.state.burst_remaining==2
    scheduler.advance_to(23200);c.expire_burst()
    assert c.state.burst_remaining==0 and c.state.burst_end_reason=='TIMEOUT'


def test_short_tracking_dropout_pauses_input_without_throwing_away_budget():
    r,v=rig();start(r,v);feed(r,v,'INDEX',2550,3000)
    for at in (3050,3100,3150):
        send(r,v,[replace(sample_frame(at),hands=())])
        assert not r.controller.state.ready
        assert r.controller.state.burst_remaining==3
    feed(r,v,'INDEX',3200,3350)
    assert not r.controller.state.ready  # no old preparation/path survives
    feed(r,v,'INDEX',3400,3450)
    assert r.controller.state.ready and not r.keyboard.sent_chords


@pytest.mark.parametrize('more_frames',[False,True])
def test_tracking_loss_at_250ms_ends_session_even_when_camera_stalls(more_frames):
    r,v=rig();start(r,v)
    send(r,v,[replace(sample_frame(2550),hands=())])
    if more_frames:
        send(r,v,[replace(sample_frame(t),hands=()) for t in range(2600,2801,50)])
    else:
        r.scheduler.advance_to(2800);r.controller.tick()
    assert r.controller.state.burst_remaining==0
    assert r.controller.state.activation==Activation.ACTIVE
    assert not r.controller.state.ready and not r.keyboard.sent_chords


def test_ui_ticks_do_not_shorten_the_explicit_dropout_grace():
    r,v=rig();start(r,v)
    send(r,v,[replace(sample_frame(2550),hands=())])
    r.scheduler.advance_to(2799);r.controller.tick()
    assert r.controller.state.burst_remaining==3 and not r.controller.state.ready
    r.scheduler.advance_to(2800);r.controller.tick()
    assert r.controller.state.burst_remaining==0


@pytest.mark.parametrize('pose,chords',[
    ('INDEX',[('ALT','LEFT'),('ALT','RIGHT'),('ALT','LEFT')]),
    ('V',[('CTRL','SHIFT','TAB'),('CTRL','TAB'),('CTRL','SHIFT','TAB')])])
@pytest.mark.parametrize('interval',[25,33,50,66])
def test_jittery_endpoints_allow_three_distinct_swipes_but_no_fourth(pose,chords,interval):
    r,v=rig();start(r,v)
    frames=[]
    for f in swipe_series(interval=interval):
        phase=(f.captured_at_ms-2550)%1400
        offset=f.hands[0].landmarks[0].x-.5
        if phase<350 or phase>=850:
            offset+=.009*math.sin(phase*math.pi/200)
        frames.append(sample_frame(f.captured_at_ms,pose,offset))
    send(r,v,frames)
    assert r.keyboard.sent_chords==chords
    assert r.controller.state.burst_remaining==0


def test_prepared_sample_during_cooldown_cannot_arm_a_future_movement():
    c,clock,scheduler,kb,fg=make_app();c.start_burst()
    c.neutral(True);scheduler.advance_to(1200)
    c.handle(event(c,clock));c.flush_executor()
    scheduler.advance_to(1500);c.prepare_continuous()
    scheduler.advance_to(1800)
    assert not c.state.ready
    c.handle(event(c,clock,id='moving-before-ready'));c.flush_executor()
    assert len(kb.sent_chords)==1 and c.state.burst_remaining==2
    c.prepare_continuous()
    assert c.state.ready


@pytest.mark.parametrize('boundary',['stop','dialog','target','mode','camera'])
def test_old_prepared_sample_cannot_arm_after_context_cancellation(boundary):
    from hand_v2.domain.models import Mode
    c,clock,scheduler,kb,fg=make_app();c.start_burst()
    if boundary=='stop':c.stop()
    elif boundary=='dialog':c.set_dialog_lock(True)
    elif boundary=='target':fg.set_other();c.refresh_target()
    elif boundary=='mode':c.set_mode(Mode.IMAGE)
    else:c.begin_camera(2)
    c.prepare_continuous()
    assert not c.state.ready and c.state.burst_remaining==0
