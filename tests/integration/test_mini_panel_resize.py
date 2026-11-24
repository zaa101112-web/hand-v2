"""REQ-06 / V2-T10,T38: physical resizing affects presentation only."""
import pytest
from PySide6.QtCore import Qt, QPoint, QPointF, QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from hand_v2.adapters.qt.mini_panel import MiniPanel
from hand_v2.bootstrap import build_runtime


def resize_drag(panel, start, delta, button=Qt.MouseButton.LeftButton):
    origin=panel.mapToGlobal(start)
    for kind, position, pressed, held in (
        (QEvent.Type.MouseButtonPress,origin,button,button),
        (QEvent.Type.MouseMove,origin+delta,Qt.MouseButton.NoButton,button),
        (QEvent.Type.MouseButtonRelease,origin+delta,button,Qt.MouseButton.NoButton),
    ):
        QApplication.sendEvent(panel,QMouseEvent(kind,QPointF(panel.mapFromGlobal(position)),
            QPointF(position),pressed,held,Qt.KeyboardModifier.NoModifier))


def make_panel(qtbot):
    runtime=build_runtime(); runtime.controller.activate()
    panel=MiniPanel(runtime.controller,lambda:None)
    qtbot.addWidget(panel); panel.show(); panel.move(120,120); qtbot.wait(20)
    return runtime,panel


@pytest.mark.parametrize('edge', ['left','right','top','bottom','top-left','top-right','bottom-left','bottom-right'])
def test_edges_and_corners_resize_without_changing_control(qtbot,edge):
    runtime,panel=make_panel(qtbot)
    before=panel.geometry(); state=runtime.controller.state
    x=2 if 'left' in edge else panel.width()-3 if 'right' in edge else panel.width()//2
    y=2 if 'top' in edge else panel.height()-3 if 'bottom' in edge else panel.height()//2
    dx=-30 if 'left' in edge else 40 if 'right' in edge else 0
    dy=-30 if 'top' in edge else 40 if 'bottom' in edge else 0
    resize_drag(panel,QPoint(x,y),QPoint(dx,dy))
    assert panel.width()==before.width()+abs(dx)
    assert panel.height()==before.height()+abs(dy)
    assert panel.x()==before.x()+min(dx,0)
    assert panel.y()==before.y()+min(dy,0)
    assert runtime.controller.state==state and runtime.keyboard.sent_chords==[]
    assert panel.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert panel.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


def test_resize_limits_and_right_button(qtbot):
    _,panel=make_panel(qtbot)
    before=panel.geometry()
    resize_drag(panel,panel.rect().bottomRight()-QPoint(2,2),QPoint(80,80),Qt.MouseButton.RightButton)
    assert panel.geometry()==before
    resize_drag(panel,panel.rect().bottomRight()-QPoint(2,2),QPoint(10000,10000))
    assert panel.screen().availableGeometry().contains(panel.geometry())
    resize_drag(panel,panel.rect().bottomRight()-QPoint(2,2),QPoint(-10000,-10000))
    assert panel.width()>=330 and panel.height()>=panel.minimumSizeHint().height()
    assert panel.rect().contains(panel.guide_button.geometry())
    assert panel.rect().contains(panel.close_button.geometry())


def test_sizes_survive_reopen_and_guide_toggle(qtbot):
    _,panel=make_panel(qtbot)
    resize_drag(panel,panel.rect().bottomRight()-QPoint(2,2),QPoint(90,50))
    compact=panel.size(); position=panel.pos()
    panel.close_button.click(); panel.show()
    assert panel.size()==compact and panel.pos()==position
    panel.guide_button.click(); qtbot.wait(20)
    resize_drag(panel,panel.rect().bottomRight()-QPoint(2,2),QPoint(0,-60))
    expanded=panel.size()
    panel.guide_button.click()
    assert panel.size()==compact
    panel.guide_button.click(); qtbot.wait(20)
    assert panel.size()==expanded
    bar=panel.guide_scroll.verticalScrollBar(); bar.setValue(bar.maximum()); qtbot.wait(20)
    last=panel.guide_rows[-1]
    assert last.mapTo(panel.guide_scroll.viewport(),last.rect().bottomLeft()).y()<=panel.guide_scroll.viewport().height()
