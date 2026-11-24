"""REQ-06 / V2-T10,T38: display controls never change gesture execution."""
from PySide6.QtCore import Qt
from hand_v2.adapters.qt.mini_panel import MiniPanel
from hand_v2.bootstrap import build_runtime


def make_panel(qtbot):
    runtime = build_runtime()
    runtime.controller.activate()
    panel = MiniPanel(runtime.controller, lambda: None)
    qtbot.addWidget(panel)
    panel.show()
    qtbot.wait(30)
    return runtime, panel


def test_close_hides_only_mini_panel_and_can_reopen(qtbot):
    runtime, panel = make_panel(qtbot)
    state = runtime.controller.state
    qtbot.mouseClick(panel.close_button, Qt.MouseButton.LeftButton)
    assert not panel.isVisible()
    assert runtime.controller.state == state
    assert runtime.keyboard.sent_chords == []
    panel.show()
    assert panel.isVisible()
    assert runtime.controller.state == state


def test_guide_expands_and_collapses_without_changing_control(qtbot):
    runtime, panel = make_panel(qtbot)
    state = runtime.controller.state
    compact_height = panel.height()
    qtbot.mouseClick(panel.guide_button, Qt.MouseButton.LeftButton)
    qtbot.wait(30)
    assert panel.guide_scroll.isVisible()
    assert panel.height() > compact_height
    assert runtime.controller.state == state
    assert runtime.keyboard.sent_chords == []
    assert panel.guide_button.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert panel.close_button.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert panel.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    qtbot.mouseClick(panel.guide_button, Qt.MouseButton.LeftButton)
    qtbot.wait(30)
    assert not panel.guide_scroll.isVisible()
    assert panel.height() == compact_height
    assert runtime.controller.state == state


def test_expanded_guide_stays_on_screen_and_last_row_is_reachable(qtbot):
    _, panel = make_panel(qtbot)
    bounds = panel.screen().availableGeometry()
    panel.move(bounds.right()-panel.width(), bounds.bottom()-panel.height())
    qtbot.mouseClick(panel.guide_button, Qt.MouseButton.LeftButton)
    qtbot.wait(30)
    assert bounds.contains(panel.geometry())
    bar = panel.guide_scroll.verticalScrollBar()
    assert bar.maximum() > 0
    bar.setValue(bar.maximum())
    qtbot.wait(30)
    assert panel.close_button.isVisible()
    assert 'Enter' in panel.guide_rows[-1].text()
    last = panel.guide_rows[-1]
    assert last.mapTo(panel.guide_scroll.viewport(), last.rect().bottomLeft()).y() <= panel.guide_scroll.viewport().height()
