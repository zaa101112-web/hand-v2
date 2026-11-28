"""Geometry regressions, not human recognition-rate measurements (V2-T42)."""
import math
from dataclasses import replace

import pytest

from hand_v2.domain.models import Gesture
from hand_v2.domain.recognition import GestureRecognizer
from hand_v2.domain.tracking import HandIdentityTracker
from tests.clap_samples import clap_frame, clap_sequence
from tests.hand_samples import sample_hand
from tests.unit.test_extended_recognition import events, frame


def ok_hand(hand_id, dx, ratio=.1, rotation=0):
    hand = sample_hand('OPEN', hand_id, dx)
    points = list(hand.landmarks)
    points[4] = replace(points[8], x=points[8].x + .24 * ratio)
    # Rotate in physical pixel space: preserve palm size in 3D, not its 2D width.
    theta = math.radians(rotation)
    anchor = (.5 + dx) * 640
    points = [replace(p, x=(anchor+(p.x*640-anchor)*math.cos(theta))/640,
                      z=(p.x*640-anchor)*math.sin(theta)/640) for p in points]
    return replace(hand, landmarks=tuple(points))


def ok_frame(at, separation=.50, ratio=.1, rotation=0):
    return frame(at, ok_hand('left', -separation/2, ratio, rotation),
                 ok_hand('right', separation/2, ratio, -rotation))


@pytest.mark.parametrize('rotation', [0, 45, 80, -80])
@pytest.mark.parametrize('separation,want', [(.70, Gesture.ZOOM_IN), (.38, Gesture.ZOOM_OUT)])
def test_ok_zoom_handles_palm_rotation_and_emits_once(rotation, separation, want):
    r = GestureRecognizer()
    results = [r.process(ok_frame(1000+t, .50 if t < 250 else separation, rotation=rotation), True)
               for t in range(0, 901, 50)]
    assert events(results) == [want]


def test_one_borderline_pinch_frame_preserves_baseline_but_cannot_confirm():
    r = GestureRecognizer(); results = []
    for t in range(0, 701, 50):
        result = r.process(ok_frame(1000+t, .50 if t < 250 else .70,
                                   ratio=.50 if t == 350 else .10), True)
        if t == 350:
            assert result.gesture is None
        results.append(result)
    assert events(results) == [Gesture.ZOOM_IN]


@pytest.mark.parametrize('kind', ['held_borderline', 'clear_release', 'new_id', 'loss', 'gap'])
def test_invalid_pinch_cannot_bridge_old_baseline(kind):
    r = GestureRecognizer(); results = []
    for t in range(0, 801, 50):
        if kind == 'gap' and 200 <= t <= 350:
            continue
        ratio = .50 if kind == 'held_borderline' and 200 <= t <= 350 else .1
        if kind == 'clear_release' and t == 200:
            ratio = .8
        f = ok_frame(1000+t, .50 if t < 250 else .70, ratio)
        if kind == 'new_id' and t >= 200:
            f = replace(f, hands=(replace(f.hands[0], hand_id='new'), f.hands[1]))
        if kind == 'loss' and t == 200:
            f = replace(f, hands=())
        results.append(r.process(f, True))
    assert not events(results)


@pytest.mark.parametrize('interval', [33, 50, 66, 90])
def test_two_fists_close_once_through_real_identity_tracker(interval):
    r = GestureRecognizer(); tracker = HandIdentityTracker(); results = []
    for f in clap_sequence(interval=interval, pose='FIST'):
        f = replace(f, hands=tracker.update(f.hands, f.image_width, f.image_height))
        results.append(r.process(f, True))
    assert events(results) == [Gesture.CLAP]
    assert all(not x.neutral for x in results)  # Fists cannot arm the controller.


def test_open_palm_clap_no_longer_closes_any_tab():
    r = GestureRecognizer()
    assert not events([r.process(f, True) for f in clap_sequence(pose='OPEN')])


def test_closed_fists_with_touching_tips_never_zoom():
    r = GestureRecognizer(); results = []
    for t in range(0, 801, 50):
        f = clap_frame(1000+t, .44 if t < 250 else .65, pose='FIST')
        hands = []
        for hand in f.hands:
            points = list(hand.landmarks); points[4] = points[8]
            hands.append(replace(hand, landmarks=tuple(points)))
        results.append(r.process(replace(f, hands=tuple(hands)), True))
    assert not events(results)


def test_repeated_ok_inward_outward_motion_never_closes_a_tab():
    r = GestureRecognizer()
    results = [r.process(ok_frame(1000+t, .5 if t < 250 or t > 550 else .2), True)
               for t in range(0, 1001, 50)]
    assert Gesture.CLAP not in events(results)


def test_pair_reason_diagnostics_are_bounded_and_exclude_landmarks():
    from tests.unit.test_vision_control import rig
    class Sink:
        def __init__(self):self.rows=[]
        def record(self, kind, **fields):self.rows.append((kind, fields))
    runtime, vision = rig(); sink = Sink(); runtime.controller.events = sink
    runtime.controller.activate()
    for t in range(0, 1001, 25):
        runtime.scheduler.advance_to(1000+t)
        vision.accept(ok_frame(1000+t, ratio=.8 if t%50 else .1))
    rows = [fields for kind, fields in sink.rows if kind == 'state']
    assert 1 <= len(rows) <= 5
    assert all('reason' in row and 'status' in row for row in rows)
    assert all(set(row) <= {'reason','status','frame_id','epoch','at_ms'} for row in rows)
