from PySide6.QtWidgets import QLabel
from hand_v2.adapters.qt.window import MainWindow
from hand_v2.adapters.timing import ManualClock
from hand_v2.bootstrap import build_runtime
from hand_v2.domain.models import Gesture


def test_main_and_mini_show_remaining_count_and_end(qtbot):
    r=build_runtime(clock=ManualClock(1000));w=MainWindow(r);qtbot.addWidget(w)
    r.controller.start_burst()
    assert '3회' in w.state_label.text() and '3회' in w.mini_panel.status.text()
    r.controller.cancel_burst('FINISHED')
    assert '연속 종료' in w.state_label.text() and '손을 펼쳐' in w.mini_panel.status.text()


def test_guide_preserves_new_two_hand_instructions_and_adds_long_fist(qtbot):
    r=build_runtime(clock=ManualClock(1000));w=MainWindow(r);qtbot.addWidget(w)
    w.select_page('guide')
    text=' '.join(x.text() for x in w.pages.currentWidget().findChildren(QLabel))
    assert all(x in text for x in ('두 주먹','양손 OK','1.5초','3회','Ctrl+W'))


def test_practice_long_fist_example_does_not_start_real_control(qtbot):
    r=build_runtime(clock=ManualClock(1000));w=MainWindow(r);qtbot.addWidget(w)
    w.select_page('practice');w._tick()
    w.practice_panel.gestures.setCurrentIndex(w.practice_panel.gestures.findData(Gesture.BURST_START))
    w.practice_panel.example()
    assert r.practice_runtime.controller.state.burst_remaining==3
    assert r.controller.state.burst_remaining==0
    assert not r.keyboard.sent_chords


def test_main_and_mini_explain_idle_timeout(qtbot):
    r=build_runtime(clock=ManualClock(1000));w=MainWindow(r);qtbot.addWidget(w)
    r.controller.start_burst();r.controller.cancel_burst('TIMEOUT')
    assert '12초간 동작 없음' in w.state_label.text()
    assert '12초간 동작 없음' in w.mini_panel.status.text()
