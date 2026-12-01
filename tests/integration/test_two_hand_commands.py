from dataclasses import replace
import pytest
from hand_v2.domain.models import Action,Gesture,Mode,Status
from tests.clap_samples import clap_sequence,clap_frame
from tests.unit.test_vision_control import rig,feed
from tests.unit.test_extended_recognition import zoom_frame
from tests.unit.test_windows_input import rig as keyboard_rig


def send(r,v,frames):
    for f in frames:
        r.scheduler.advance_to(f.captured_at_ms);v.accept(f);r.controller.flush_executor()


def prepared():
    r,v=rig();feed(r,v,'V',1000,1600);feed(r,v,'OPEN',1650,1850)
    return r,v


def test_one_clap_sends_one_close_and_requires_release_and_cooldown():
    r,v=prepared();send(r,v,clap_sequence(1900))
    assert r.keyboard.sent_chords==[('CTRL','W')]
    send(r,v,clap_sequence(3050))
    assert r.keyboard.sent_chords==[('CTRL','W')]
    feed(r,v,'OPEN',4200,4500)
    send(r,v,clap_sequence(4550))
    assert r.keyboard.sent_chords==[('CTRL','W')]*2


@pytest.mark.parametrize('separation,chord',[(.70,('CTRL','ADD')),(.38,('CTRL','SUBTRACT'))])
def test_two_hand_zoom_reaches_keyboard_without_closing_tab(separation,chord):
    r,v=prepared()
    send(r,v,[zoom_frame(1900+t,.50 if t<250 else separation) for t in range(0,1001,50)])
    assert r.keyboard.sent_chords==[chord]


def test_switching_chrome_during_clap_discards_candidate():
    r,v=prepared()
    for f in clap_sequence(1900):
        r.scheduler.advance_to(f.captured_at_ms)
        if f.captured_at_ms==2350:r.foreground.set_chrome(99)
        v.accept(f);r.controller.flush_executor()
    assert r.keyboard.sent_chords==[]


def test_image_mode_clap_cannot_send_chrome_keys():
    r,v=prepared();r.controller.set_mode(Mode.IMAGE)
    feed(r,v,'OPEN',1900,2200);send(r,v,clap_sequence(2250))
    assert r.keyboard.sent_chords==[]


@pytest.mark.parametrize('partial',[False,True])
def test_close_tab_native_key_order_and_cleanup(partial):
    _,api,_,keyboard,cmd=keyboard_rig()
    if partial:api.counts=[2]
    result,state=keyboard.submit_chord(replace(cmd,action=Action.CLOSE_TAB),('CTRL','W'))
    assert [(key.vk,key.flags) for key in api.calls[0]]==[(0x11,0),(0x57,0),(0x57,2),(0x11,2)]
    assert result.status==(Status.FAILED if partial else Status.SENT)
    assert not state.owned_keys


def test_practice_clap_example_is_safe_and_accepts_combo_enum(qtbot):
    from hand_v2.bootstrap import build_runtime
    from hand_v2.adapters.timing import ManualClock
    from hand_v2.adapters.qt.window import MainWindow
    r=build_runtime(clock=ManualClock(1000));w=MainWindow(r);qtbot.addWidget(w)
    w.select_page('practice');w._tick();p=r.practice_runtime
    p.controller.activate();p.controller.neutral(True);p.scheduler.advance_to(1180)
    index=w.practice_panel.gestures.findData(Gesture.CLAP)
    w.practice_panel.gestures.setCurrentIndex(index)
    w.practice_panel.example()
    assert p.keyboard.sent_chords==[('CTRL','W')]
    assert r.keyboard.sent_chords==[]


@pytest.mark.parametrize('blocked',['foreground','held_w'])
def test_native_close_tab_boundary_rechecks_target_and_user_keys(blocked):
    _,api,_,keyboard,cmd=keyboard_rig()
    if blocked=='foreground':api.current=(20,200,5678,'C:/Other/notepad.exe')
    else:api.pressed.add(0x57)
    result,state=keyboard.submit_chord(replace(cmd,action=Action.CLOSE_TAB),('CTRL','W'))
    assert result.status==Status.BLOCKED and not api.calls and not state.owned_keys
