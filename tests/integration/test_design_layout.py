"""REQ-06 / V2-T38: restyling must keep controls and live feedback readable."""
from hand_v2.bootstrap import build_runtime
from hand_v2.adapters.qt.window import MainWindow


def test_control_footer_fits_default_window(qtbot):
    w=MainWindow(build_runtime('WINDOWS_REAL')); qtbot.addWidget(w)
    w.resize(1280,860); w.show(); qtbot.wait(80)
    scroll=w.pages.currentWidget()
    assert scroll.verticalScrollBar().maximum()==0
    assert scroll.horizontalScrollBar().maximum()==0


def test_practice_progress_shows_all_current_tasks(qtbot):
    w=MainWindow(build_runtime()); qtbot.addWidget(w)
    w.show(); w.select_page('practice'); w._tick(); qtbot.wait(80)
    tasks=w.practice_panel.tasks
    from hand_v2.application.practice import PracticeProgress
    count=len(PracticeProgress.TASKS)
    assert len(tasks.text().splitlines())==count
    assert tasks.height()>=tasks.fontMetrics().lineSpacing()*count
