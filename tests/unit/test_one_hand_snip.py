"""G17: authored landmarks verify policy, not real-camera recognition accuracy."""
from dataclasses import replace

import pytest

from hand_v2.bootstrap import build_runtime
from hand_v2.adapters.timing import ManualClock
from hand_v2.domain.models import Gesture, Action, Mode, GestureEvent, Status, ExecutionMode
from hand_v2.domain.recognition import GestureRecognizer
from hand_v2.domain.mapping import action_for, target_for
from tests.hand_samples import sample_frame, sample_hand


def emitted(outputs):
    return [r.gesture.value for r in outputs if r.gesture]


@pytest.mark.parametrize('duration,expected', [(799, []), (800, ['G17']), (1600, ['G17'])])
def test_one_l_hold_boundary_and_no_repeat(duration, expected):
    r = GestureRecognizer()
    frames = [sample_frame(1000+t, 'L') for t in list(range(0, duration, 50))+[duration]]
    assert emitted([r.process(f, True) for f in frames]) == expected


@pytest.mark.parametrize('break_kind', ['gap', 'loss', 'id', 'epoch', 'pose', 'second_hand', 'not_ready'])
def test_l_hold_cannot_accumulate_across_interruption(break_kind):
    r = GestureRecognizer()
    for t in range(1000, 1751, 50):r.process(sample_frame(t, 'L'), True)
    f = sample_frame(1800, 'L')
    if break_kind == 'loss':f = replace(f, hands=())
    if break_kind == 'pose':f = sample_frame(1800, 'INDEX')
    if break_kind == 'second_hand':f = replace(f, hands=f.hands+(sample_hand('L', 'h2'),))
    if break_kind == 'id':f = sample_frame(1800, 'L', hand_id='h2')
    if break_kind == 'epoch':f = sample_frame(1800, 'L', epoch=2)
    if break_kind == 'gap':f = sample_frame(1900, 'L')
    assert r.process(f, True, ready=break_kind != 'not_ready').gesture is None
    # Every interruption needs a fresh full hold.
    assert r.process(sample_frame(f.captured_at_ms+50, 'L'), True).gesture is None


def test_waiting_and_not_ready_never_open_snipping_tool():
    for active, ready in [(False, True), (True, False)]:
        r = GestureRecognizer()
        assert emitted([r.process(sample_frame(t, 'L'), active, ready) for t in range(1000, 2501, 50)]) == []


def test_three_preempts_one_l_and_still_stops():
    r = GestureRecognizer()
    for t in range(1000, 1751, 50):r.process(sample_frame(t, 'L'), True)
    assert emitted([r.process(sample_frame(t, 'THREE'), True) for t in range(1800, 2201, 50)]) == ['G02']


class Launcher:
    def __init__(self, fail=False):self.calls=0;self.fail=fail
    def open_overlay(self):
        self.calls+=1
        if self.fail:raise OSError('unavailable')


def armed_runtime(mode=Mode.BROWSER):
    r=build_runtime(clock=ManualClock(1000))
    r.controller.set_mode(mode)
    r.controller.activate();r.controller.neutral(True)
    r.scheduler.advance_to(1180)
    return r


def execute(r, gesture, event_id='snip'):
    c=r.controller;now=r.clock.now_ms()
    c.handle(GestureEvent(event_id, gesture, ('h1',), now, now, c.state.context_version, c.state.camera_epoch))
    c.flush_executor()


@pytest.mark.parametrize('mode', [Mode.BROWSER, Mode.IMAGE])
def test_snip_app_command_opens_once_without_chrome_keys_and_waits_for_continue(mode):
    r=armed_runtime(mode);c=r.controller;launcher=Launcher();r.workspace.snipping_tool=launcher
    gesture=Gesture('G17')
    assert action_for(mode,gesture)==Action.OPEN_SNIPPING_TOOL
    assert target_for(mode,Action.OPEN_SNIPPING_TOOL)=='APP'
    r.foreground.set_other()
    execute(r,gesture)
    assert launcher.calls==1 and not r.keyboard.sent_chords
    assert c.state.last_execution.status==Status.SENT
    assert c.state.confirmation_pending and c.state.confirmation_reason=='SNIPPING_TOOL'
    c.neutral(True);r.scheduler.advance_to(5000)
    execute(r,gesture,'blocked')
    assert launcher.calls==1 and not c.state.ready
    c.ack_confirmation()
    assert not c.state.ready and not c.state.confirmation_reason
    c.neutral(True);r.scheduler.advance_to(5180)
    execute(r,gesture,'again')
    assert launcher.calls==2
    r.close()


def test_snip_launch_failure_is_visible_and_can_retry_without_keyboard_error_lock():
    r=armed_runtime();r.workspace.snipping_tool=Launcher(fail=True)
    execute(r,Gesture('G17'))
    assert r.controller.state.last_execution.reason=='SNIPPING_TOOL_FAILED'
    assert r.controller.state.last_execution.status==Status.FAILED
    assert not r.controller.state.confirmation_pending
    assert 'INPUT_FAILED' not in r.controller.state.blocked_reasons
    assert not r.keyboard.sent_chords
    r.workspace.snipping_tool.fail=False
    r.controller.neutral(True);r.scheduler.advance_to(2680)
    execute(r,Gesture.SNIP,'retry')
    assert r.workspace.snipping_tool.calls==2
    assert r.controller.state.confirmation_pending
    r.close()


@pytest.mark.parametrize('mode',[ExecutionMode.SIMULATED,ExecutionMode.REPLAY])
def test_non_real_bootstrap_has_no_external_launcher(mode):
    r=build_runtime(mode,clock=ManualClock(1000))
    assert r.workspace.snipping_tool is None
    r.close()


def test_practice_workspace_does_not_call_even_injected_launcher():
    r=armed_runtime();r.workspace.practice=True;r.workspace.snipping_tool=Launcher()
    execute(r,Gesture('G17'))
    assert r.workspace.snipping_tool.calls==0
    assert not r.controller.state.confirmation_pending
    r.close()


def test_fixed_windows_launcher_requests_overlay_without_keyboard_or_shell_command():
    from hand_v2.adapters.windows.snipping import WindowsSnippingTool
    requests=[]
    WindowsSnippingTool(startfile=requests.append).open_overlay()
    assert requests==['ms-screensketch:']


def test_landmarks_to_launcher_pending_stop_and_practice_isolation():
    from tests.unit.test_vision_control import rig, feed
    from hand_v2.application.practice import PracticeActions
    from hand_v2.domain.models import Activation
    for practice in (False, True):
        r,v=rig();launcher=Launcher();r.workspace.snipping_tool=launcher
        if practice:r.controller.app_actions=PracticeActions(r.clock)
        feed(r,v,'V',1000,1600);feed(r,v,'OPEN',1650,1850)
        feed(r,v,'L',1900,3500)
        assert launcher.calls==(0 if practice else 1)
        assert r.controller.state.confirmation_pending is (not practice)
        assert not r.keyboard.sent_chords
        feed(r,v,'THREE',3550,3900)
        assert r.controller.state.activation==Activation.WAITING
        r.close()


def test_capture_mode_cannot_nest_windows_snip():
    assert action_for(Mode.CAPTURE,Gesture.SNIP) is None
