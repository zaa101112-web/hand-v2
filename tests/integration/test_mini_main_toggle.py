"""REQ-06 / V2-T10,T38: main-window visibility is independent of control."""
from PySide6.QtCore import Qt
from hand_v2.bootstrap import build_runtime
from hand_v2.adapters.qt.window import MainWindow


def make_window(qtbot):
    r=build_runtime(); r.controller.activate()
    w=MainWindow(r); qtbot.addWidget(w); w.show(); w.show_mini_panel()
    qtbot.wait(30)
    return r,w


def test_mini_button_minimizes_and_restores_without_stopping(qtbot):
    r,w=make_window(qtbot); panel=w.mini_panel
    state=r.controller.state; wanted=r.camera_wanted
    assert panel.main_button.text()=='메인 닫기'
    qtbot.mouseClick(panel.main_button,Qt.MouseButton.LeftButton); qtbot.wait(30)
    assert w.isMinimized() and not w._closing
    assert panel.isVisible() and panel.main_button.text()=='메인 열기'
    assert w.timer.isActive() and r.camera_wanted==wanted
    assert r.controller.state==state and r.keyboard.sent_chords==[]
    qtbot.mouseClick(panel.main_button,Qt.MouseButton.LeftButton); qtbot.wait(30)
    assert w.isVisible() and not w.isMinimized()
    assert panel.main_button.text()=='메인 닫기'
    assert r.controller.state==state and r.keyboard.sent_chords==[]


def test_external_minimize_restore_and_hide_update_label(qtbot):
    r,w=make_window(qtbot); panel=w.mini_panel; state=r.controller.state
    w.showMinimized(); qtbot.wait(30)
    assert panel.main_button.text()=='메인 열기'
    w.showNormal(); qtbot.wait(30)
    assert panel.main_button.text()=='메인 닫기'
    w.hide(); qtbot.wait(30)
    assert panel.main_button.text()=='메인 열기'
    qtbot.mouseClick(panel.main_button,Qt.MouseButton.LeftButton); qtbot.wait(30)
    assert w.isVisible() and panel.main_button.text()=='메인 닫기'
    assert r.controller.state==state


def test_reopened_mini_uses_current_main_state(qtbot):
    _,w=make_window(qtbot); panel=w.mini_panel
    panel.hide(); w.showMinimized(); w.show_mini_panel(); qtbot.wait(30)
    assert panel.main_button.text()=='메인 열기'
    assert panel.main_button.focusPolicy()==Qt.FocusPolicy.NoFocus
    assert panel.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
