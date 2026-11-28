from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from hand_v2.adapters.qt.window import MainWindow
from hand_v2.adapters.timing import ManualClock
from hand_v2.bootstrap import build_runtime
from hand_v2.domain.recognition import GestureRecognizer
from tests.unit.test_fist_close_reliability import deliberate_bump


def test_chrome_overlay_shows_current_fist_step_without_taking_focus(qtbot):
    runtime = build_runtime(clock=ManualClock(1000))
    window = MainWindow(runtime)
    qtbot.addWidget(window)
    panel = window.mini_panel
    recognizer = GestureRecognizer()
    seen = set()
    for frame in deliberate_bump():
        result = recognizer.process(frame, True)
        if result.reason not in ('CLAP_HOLD', 'CLAP_APART', 'CLAP_REOPEN'):
            continue
        seen.add(result.reason)
        window.render_state(replace(runtime.controller.state, last_candidate=result.candidate))
        labels = [label.text() for label in panel.findChildren(QLabel)]
        assert result.candidate in labels
    assert seen == {'CLAP_HOLD', 'CLAP_APART', 'CLAP_REOPEN'}
    window.render_state(replace(runtime.controller.state, last_candidate='손 없음'))
    assert '손 없음' in [label.text() for label in panel.findChildren(QLabel)]
    assert panel.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert panel.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
