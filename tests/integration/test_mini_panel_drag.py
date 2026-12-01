"""Physical title-bar dragging is UI-only and must not affect hand control."""
from PySide6.QtCore import Qt, QPoint, QPointF, QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from hand_v2.adapters.qt.mini_panel import MiniPanel
from hand_v2.adapters.qt.window import MainWindow
from hand_v2.bootstrap import build_runtime


def drag_event(widget, kind, global_position, button, buttons):
    event=QMouseEvent(kind, QPointF(widget.mapFromGlobal(global_position)),
                      QPointF(global_position), button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget,event)


def drag(panel, delta, button=Qt.MouseButton.LeftButton):
    handle=panel.drag_handle
    start=handle.mapToGlobal(handle.rect().center())
    drag_event(handle,QEvent.Type.MouseButtonPress,start,button,button)
    drag_event(handle,QEvent.Type.MouseMove,start+delta,Qt.MouseButton.NoButton,button)
    drag_event(handle,QEvent.Type.MouseButtonRelease,start+delta,button,Qt.MouseButton.NoButton)


def test_drag_moves_only_window_and_preserves_control(qtbot):
    r=build_runtime(); r.controller.activate()
    p=MiniPanel(r.controller,lambda:None); qtbot.addWidget(p); p.show(); p.move(40,40)
    state=r.controller.state; before=p.pos()
    drag(p,QPoint(100,60))
    assert p.pos()==before+QPoint(100,60)
    assert r.controller.state==state and r.keyboard.sent_chords==[]
    assert p.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert p.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    # Releasing the physical mouse ends the move.
    end=p.pos()
    drag_event(p.drag_handle,QEvent.Type.MouseMove,QPoint(10,10),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton)
    assert p.pos()==end


def test_right_drag_does_not_move_and_left_drag_stays_on_screen(qtbot):
    p=MiniPanel(build_runtime().controller,lambda:None); qtbot.addWidget(p); p.show(); p.move(40,40)
    before=p.pos(); drag(p,QPoint(30,30),Qt.MouseButton.RightButton)
    assert p.pos()==before
    drag(p,QPoint(-1000,-1000))
    assert p.screen().availableGeometry().contains(p.geometry())
    qtbot.mouseClick(p.guide_button,Qt.MouseButton.LeftButton)
    drag(p,QPoint(10000,10000))
    assert p.screen().availableGeometry().contains(p.geometry())


def test_user_position_survives_close_and_reopen(qtbot):
    w=MainWindow(build_runtime()); qtbot.addWidget(w); w.show(); w.show_mini_panel()
    p=w.mini_panel; p.move(40,40); drag(p,QPoint(80,30))
    chosen=p.pos()
    qtbot.mouseClick(p.close_button,Qt.MouseButton.LeftButton)
    assert not p.isVisible()
    w.show_mini_panel()
    assert p.isVisible() and p.pos()==chosen
