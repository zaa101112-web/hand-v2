"""V2-T47: deliberate near/reopen without forcing fist overlap.

Authored paths over model-derived joints, not a human success-rate measurement.
"""
from dataclasses import replace

import pytest

from hand_v2.domain.models import Gesture
from hand_v2.domain.pair_geometry import describe_pair_hand
from hand_v2.domain.recognition import GestureRecognizer
from hand_v2.domain.tracking import HandIdentityTracker
from tests.unit.test_fist_image_distance import projected_fists
from tests.unit.test_extended_recognition import events


def near_frame(at, separation, left_share=.5, start=2.4):
    frame = projected_fists(at, separation)
    scale = sum(describe_pair_hand(h, 640, 480).image_size for h in frame.hands) / 2
    shift = (left_share - .5) * (start - separation) * scale / 640
    return replace(frame, hands=tuple(replace(h, landmarks=tuple(
        replace(p, x=p.x + shift) for p in h.landmarks)) for h in frame.hands))


def near_bump(start=1000, interval=50, left_share=.5, nearest=1.55, reopen=True):
    for t in range(0, 2301, interval):
        gap = 2.4 if t <= 300 else 2.4 - (2.4-nearest)*min(1, (t-300)/800)
        if t > 1200 and reopen:
            gap = nearest + (2.4-nearest)*min(1, (t-1200)/650)
        yield near_frame(start+t, gap, left_share)


@pytest.mark.parametrize('interval', [33, 50, 66, 90])
@pytest.mark.parametrize('left_share', [.5, .85, 1.0, 0.0])
def test_visible_fists_near_and_reopen_once_with_unequal_hand_motion(interval, left_share):
    r = GestureRecognizer(); tracker = HandIdentityTracker(); out = []
    for frame in near_bump(interval=interval, left_share=left_share):
        frame = replace(frame, hands=tracker.update(frame.hands,640,480))
        out.append(r.process(frame, True))
    assert events(out) == [Gesture.CLAP]


def test_small_preparation_adjustment_does_not_start_close_timeout():
    r = GestureRecognizer()
    for at in range(1000, 1301, 50): r.process(near_frame(at,2.4),True)
    for at in range(1350, 3101, 50):
        result = r.process(near_frame(at,2.28,left_share=1),True)
        assert result.gesture is None
        assert result.reason == 'CLAP_APART'


@pytest.mark.parametrize('nearest', [1.9, 2.0, 2.2])
def test_small_or_distant_approach_does_not_close(nearest):
    r = GestureRecognizer()
    assert not events([r.process(f,True) for f in near_bump(nearest=nearest)])


def test_near_fists_without_reopen_never_close():
    r = GestureRecognizer()
    assert not events([r.process(f,True) for f in near_bump(reopen=False)])


def test_translating_both_fists_together_never_closes():
    r = GestureRecognizer(); out = []
    for t in range(0,2301,50):
        f = near_frame(1000+t,2.4)
        f = replace(f,hands=tuple(replace(h,landmarks=tuple(
            replace(p,x=p.x+min(t,1000)/10000) for p in h.landmarks)) for h in f.hands))
        out.append(r.process(f,True))
    assert not events(out)


def test_near_path_reaches_controller_once_and_requires_rearm():
    from tests.integration.test_two_hand_commands import prepared, send
    r,v=prepared()
    send(r,v,near_bump(start=1900,left_share=1))
    assert r.keyboard.sent_chords == [('CTRL','W')]
    send(r,v,near_bump(start=4250,left_share=1))
    assert r.keyboard.sent_chords == [('CTRL','W')]


def test_waiting_and_wrong_foreground_still_block_close():
    from tests.unit.test_vision_control import rig
    from tests.integration.test_two_hand_commands import prepared,send
    r,v=rig();send(r,v,near_bump())
    assert r.keyboard.sent_chords == []
    r,v=prepared();r.foreground.set_other(99);send(r,v,near_bump(start=1900))
    assert r.keyboard.sent_chords == []
