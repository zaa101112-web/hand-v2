"""ADR-24: a V swipe in an explicitly opened snipping session captures once."""
from dataclasses import replace
import pytest

from hand_v2.domain.models import Action, Command, ForegroundSnapshot, Gesture, Status, Activation,Result
from hand_v2.adapters.windows.snipping import WindowsSnippingTool
from tests.unit.test_one_hand_snip import armed_runtime, execute, Launcher
from tests.unit.test_vision_control import rig, feed


SNIP_PATH='C:/Program Files/WindowsApps/Microsoft.ScreenSketch_11.2609.15.0_x64__8wekyb3d8bbwe/SnippingTool/SnippingTool.exe'


def set_snipping(r, hwnd=30):
    r.foreground.current=ForegroundSnapshot(r.clock.now_ms(),hwnd,300,8765,SNIP_PATH,'OK')
    r.controller.refresh_target()


class Snipper(Launcher):
    def __init__(self, fail=False):super().__init__();self.fullscreen=[];self.fail_capture=fail
    def capture_fullscreen(self, command):
        if self.fail_capture:raise OSError('capture unavailable')
        self.fullscreen.append(command)
    def submit_fullscreen(self, command):
        self.capture_fullscreen(command)
        return Result(command.command_id,command.context_version,command.issued_at_ms,Status.SENT,'SNIPPING_FULLSCREEN_REQUESTED')


def ready_snip():
    r=armed_runtime();r.workspace.snipping_tool=Snipper()
    execute(r,Gesture.SNIP)
    set_snipping(r)
    r.controller.neutral(True);r.scheduler.advance_to(2680)
    return r


@pytest.mark.parametrize('gesture',[Gesture.TAB_LEFT,Gesture.TAB_RIGHT])
def test_horizontal_v_in_snip_session_captures_once_and_never_tabs(gesture):
    r=ready_snip();c=r.controller
    execute(r,gesture,'capture')
    assert len(r.workspace.snipping_tool.fullscreen)==1
    assert not r.keyboard.sent_chords
    assert c.state.snipping_stage=='DONE' and c.state.confirmation_pending
    c.neutral(True);r.scheduler.advance_to(5000)
    execute(r,gesture,'repeat')
    assert len(r.workspace.snipping_tool.fullscreen)==1
    c.ack_confirmation();r.foreground.set_chrome();c.refresh_target()
    c.neutral(True);r.scheduler.advance_to(5180)
    execute(r,gesture,'chrome')
    assert len(r.keyboard.sent_chords)==1
    r.close()


@pytest.mark.parametrize('interruption',['no_release','not_snipping','changed_before_flush','stop','expired','bookmark','dialog','mode'])
def test_snip_swipe_is_rejected_outside_its_fresh_ready_session(interruption):
    r=ready_snip();c=r.controller
    if interruption=='no_release':c._set(snipping_stage='REARM')
    if interruption=='not_snipping':r.foreground.set_chrome()
    if interruption=='stop':c.stop('F8')
    if interruption=='bookmark':c._set(confirmation_reason='BOOKMARK')
    if interruption=='dialog':c.set_dialog_lock(True)
    if interruption=='mode':
        from hand_v2.domain.models import Mode
        c.set_mode(Mode.IMAGE)
    from tests.unit.test_controller import event
    c.handle(event(c,r.clock,Gesture.TAB_LEFT,id='capture'))
    if interruption=='changed_before_flush':r.foreground.set_other()
    if interruption=='expired':r.scheduler.advance_to(r.clock.now_ms()+251)
    c.flush_executor()
    assert r.workspace.snipping_tool.fullscreen==[]
    assert r.keyboard.sent_chords==[]
    r.close()


@pytest.mark.parametrize('gesture',[Gesture.LEFT,Gesture.PAGE_UP,Gesture.PAGE_DOWN,Gesture.THUMB,Gesture.CLAP,Gesture.FRAME])
def test_snip_session_ignores_other_commands(gesture):
    r=ready_snip();execute(r,gesture,'other')
    assert not r.workspace.snipping_tool.fullscreen and not r.keyboard.sent_chords
    r.close()


def test_failed_capture_can_retry_after_fresh_release_without_keyboard_failure_lock():
    r=ready_snip();c=r.controller;r.workspace.snipping_tool.fail_capture=True
    execute(r,Gesture.TAB_LEFT,'fail')
    assert c.state.last_execution.reason=='SNIPPING_CAPTURE_FAILED'
    assert c.state.snipping_stage=='REARM' and not c.state.blocked_reasons
    r.workspace.snipping_tool.fail_capture=False
    c.neutral(True);r.scheduler.advance_to(4180)
    execute(r,Gesture.TAB_RIGHT,'retry')
    assert len(r.workspace.snipping_tool.fullscreen)==1
    r.close()


@pytest.mark.parametrize('direction',[-1,1])
def test_landmarks_l_open_release_and_v_swipe_reach_fullscreen_once(direction):
    r,v=rig();r.workspace.snipping_tool=Snipper()
    feed(r,v,'V',1000,1600);feed(r,v,'OPEN',1650,1850)
    feed(r,v,'L',1900,2700);set_snipping(r)
    feed(r,v,'OPEN',2750,4250)
    feed(r,v,'V',4300,4800,lambda t:direction*.24*t/500)
    assert len(r.workspace.snipping_tool.fullscreen)==1
    assert not r.keyboard.sent_chords
    feed(r,v,'OPEN',4850,6500)
    feed(r,v,'V',6550,7050,lambda t:-direction*.24*t/500)
    assert len(r.workspace.snipping_tool.fullscreen)==1
    feed(r,v,'THREE',7100,7450)
    assert r.controller.state.activation==Activation.WAITING
    r.close()


@pytest.mark.parametrize('path,allowed',[(SNIP_PATH,True),('C:/temp/SnippingTool.exe',False),
    ('C:/Chrome/chrome.exe',False),(SNIP_PATH.replace('__8wekyb3d8bbwe','__unknown'),False)])
def test_only_installed_microsoft_snipping_tool_is_a_capture_target(path,allowed):
    snap=ForegroundSnapshot(1000,30,300,8765,path,'OK')
    assert snap.is_snipping_tool is allowed


def test_windows_fullscreen_request_rechecks_target_and_expiration():
    r=ready_snip();requests=[]
    def capture(command,allowed):
        assert allowed()
        requests.append(command.command_id)
    port=WindowsSnippingTool(startfile=requests.append,foreground=r.foreground,clock=r.clock,capture=capture)
    cmd=Command('capture','event',Action.SNIP_FULLSCREEN,'SNIPPING_TOOL',r.controller.state.context_version,
                r.clock.now_ms(),r.clock.now_ms()+250,r.foreground.snapshot())
    port.capture_fullscreen(cmd)
    assert requests==['capture']
    r.foreground.set_other()
    with pytest.raises(OSError):port.capture_fullscreen(cmd)
    set_snipping(r);r.scheduler.advance_to(cmd.deadline_ms+1)
    with pytest.raises(OSError):port.capture_fullscreen(cmd)
    assert len(requests)==1
    r.close()
