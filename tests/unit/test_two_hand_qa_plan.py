import pytest
from hand_v2.bootstrap import build_runtime
from hand_v2.adapters.timing import ManualClock
from scripts import verify_two_hand_chrome as qa


@pytest.mark.parametrize('relative_contact',[False,True])
def test_qa_plan_uses_production_recognizer_and_exactly_three_commands(relative_contact):
    r=build_runtime(clock=ManualClock(1000))
    for f in qa.frames(relative_contact=relative_contact):
        from dataclasses import replace
        r.scheduler.advance_to(f.captured_at_ms)
        r.vision.accept(replace(f,camera_epoch=r.controller.state.camera_epoch))
        r.controller.flush_executor()
    assert r.keyboard.sent_chords==[('CTRL','ADD'),('CTRL','SUBTRACT'),('CTRL','W')]


@pytest.mark.parametrize('same_window,clap_seen,tab_unloaded,elapsed,allowed',[
    (True,True,True,0,True),(True,True,True,999,True),(True,True,True,1001,False),
    (False,True,True,0,False),(True,False,True,0,False),(True,True,False,0,False),
])
def test_only_confirmed_close_allows_bounded_observation_pause(same_window,clap_seen,tab_unloaded,elapsed,allowed):
    assert qa.can_wait_for_closed_tab(same_window,clap_seen,tab_unloaded,elapsed)==allowed
