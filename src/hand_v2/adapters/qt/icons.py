"""Small, consistent vector icons drawn by Qt, without fonts or external assets.

All artwork uses a 24-unit grid and round line caps. The icons are decorative;
controls should keep their visible text and accessible names.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget


def _path(painter: QPainter, *points: tuple[float, float]) -> None:
    path = QPainterPath(QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(*point)
    painter.drawPath(path)


def _hand(painter: QPainter, pose: str) -> None:
    """Finger outlines; a hand cue remains recognizable at small UI sizes."""
    path = QPainterPath()
    if pose == "palm":
        path.moveTo(6.8, 12.4)
        path.lineTo(6.0, 5.4)
        path.cubicTo(5.8, 3.3, 8.6, 3.0, 8.9, 5.1)
        path.lineTo(9.6, 10.4)
        path.lineTo(9.6, 3.7)
        path.cubicTo(9.6, 1.5, 12.5, 1.5, 12.5, 3.7)
        path.lineTo(12.5, 10.1)
        path.lineTo(13.2, 4.8)
        path.cubicTo(13.5, 2.7, 16.2, 3.0, 16.0, 5.1)
        path.lineTo(15.4, 11.0)
        path.lineTo(16.7, 7.2)
        path.cubicTo(17.4, 5.2, 20.0, 6.1, 19.3, 8.2)
        path.lineTo(17.8, 16.8)
        path.cubicTo(17.2, 20.0, 15.1, 22.0, 11.9, 22.0)
        path.cubicTo(9.5, 22.0, 7.8, 20.9, 6.2, 18.6)
        path.lineTo(2.9, 13.7)
        path.cubicTo(1.8, 12.1, 4.0, 10.5, 5.2, 12.0)
        path.lineTo(7.5, 14.7)
    elif pose == "fist":
        path.moveTo(6.1, 11.6)
        path.lineTo(6.1, 7.7)
        path.cubicTo(6.1, 5.4, 9.4, 5.4, 9.4, 7.7)
        path.lineTo(9.4, 10.1)
        path.lineTo(9.4, 6.4)
        path.cubicTo(9.4, 4.2, 12.7, 4.2, 12.7, 6.4)
        path.lineTo(12.7, 10.0)
        path.lineTo(12.7, 7.0)
        path.cubicTo(12.7, 4.9, 16.0, 4.9, 16.0, 7.0)
        path.lineTo(16.0, 10.4)
        path.lineTo(16.0, 8.7)
        path.cubicTo(16.0, 6.6, 19.1, 6.6, 19.1, 8.7)
        path.lineTo(19.1, 15.9)
        path.cubicTo(19.1, 19.3, 16.9, 21.3, 13.8, 21.3)
        path.lineTo(10.4, 21.3)
        path.cubicTo(7.0, 21.3, 4.8, 19.6, 4.3, 16.7)
        path.lineTo(3.7, 13.7)
        path.cubicTo(3.3, 11.7, 5.1, 10.8, 6.8, 11.5)
        path.lineTo(11.4, 13.0)
        path.cubicTo(13.2, 13.6, 12.5, 16.2, 10.7, 15.7)
        path.lineTo(7.8, 14.9)
    elif pose == "point":
        path.moveTo(8.0, 13.5)
        path.lineTo(8.0, 3.8)
        path.cubicTo(8.0, 1.4, 11.5, 1.4, 11.5, 3.8)
        path.lineTo(11.5, 11.0)
        path.cubicTo(11.5, 8.7, 14.6, 8.7, 14.6, 11.0)
        path.cubicTo(14.6, 9.5, 17.4, 9.6, 17.4, 11.8)
        path.cubicTo(17.4, 10.7, 20.0, 11.3, 20.0, 13.3)
        path.lineTo(19.4, 17.5)
        path.cubicTo(19.0, 20.4, 17.1, 22.0, 14.0, 22.0)
        path.lineTo(11.8, 22.0)
        path.cubicTo(9.3, 22.0, 7.6, 20.7, 6.4, 18.6)
        path.lineTo(3.4, 14.1)
        path.cubicTo(2.2, 12.3, 4.7, 10.7, 5.9, 12.3)
        path.lineTo(8.1, 15.0)
    elif pose == "victory":
        path.moveTo(8.4, 13.4)
        path.lineTo(5.4, 4.2)
        path.cubicTo(4.7, 2.0, 7.8, 1.0, 8.6, 3.3)
        path.lineTo(11.3, 10.0)
        path.lineTo(13.5, 3.2)
        path.cubicTo(14.2, 1.0, 17.3, 2.0, 16.6, 4.2)
        path.lineTo(14.9, 10.5)
        path.cubicTo(15.5, 9.0, 18.1, 9.7, 18.1, 11.6)
        path.cubicTo(18.9, 10.7, 21.0, 11.5, 20.5, 13.6)
        path.lineTo(19.5, 17.7)
        path.cubicTo(18.9, 20.6, 16.9, 22.0, 13.9, 22.0)
        path.lineTo(11.9, 22.0)
        path.cubicTo(9.4, 22.0, 7.9, 20.6, 6.4, 18.5)
        path.lineTo(3.6, 14.6)
        path.cubicTo(2.4, 12.8, 4.8, 11.2, 6.1, 12.8)
        path.lineTo(9.4, 16.0)
    elif pose == "three":
        # HAND-v2 STOP: thumb, index and middle extended; ring/pinky folded.
        path.moveTo(7.6, 12.4)
        path.lineTo(5.9, 4.2)
        path.cubicTo(5.4, 1.8, 8.5, 1.2, 9.0, 3.6)
        path.lineTo(10.5, 10.2)
        path.lineTo(12.6, 3.0)
        path.cubicTo(13.2, 0.9, 16.3, 1.7, 15.7, 4.0)
        path.lineTo(14.0, 11.5)
        path.cubicTo(14.2, 9.7, 17.3, 10.0, 17.3, 12.0)
        path.cubicTo(18.0, 10.7, 20.5, 11.5, 20.2, 13.6)
        path.lineTo(19.6, 17.8)
        path.cubicTo(19.2, 20.5, 17.2, 22.0, 14.3, 22.0)
        path.lineTo(11.3, 22.0)
        path.cubicTo(9.0, 22.0, 7.3, 20.5, 6.0, 18.4)
        path.lineTo(1.5, 11.6)
        path.cubicTo(0.2, 9.6, 2.7, 7.9, 4.2, 9.6)
        path.lineTo(7.6, 13.5)
        painter.drawPath(path)
        path = QPainterPath()
        path.moveTo(14.0, 11.5)
        path.lineTo(13.8, 15.1)
        path.cubicTo(13.8, 17.0, 16.5, 17.2, 16.9, 15.3)
        path.lineTo(17.3, 12.0)
        path.moveTo(16.9, 15.3)
        path.cubicTo(17.1, 17.1, 19.2, 17.2, 19.7, 15.4)
    elif pose == "thumbs_up":
        path.moveTo(6.0, 12.0)
        path.lineTo(9.0, 8.3)
        path.cubicTo(10.0, 7.0, 10.7, 4.8, 10.7, 2.5)
        path.cubicTo(10.7, 1.5, 13.7, 1.7, 14.0, 3.7)
        path.cubicTo(14.3, 5.7, 13.4, 8.4, 12.8, 10.0)
        path.lineTo(18.9, 10.0)
        path.cubicTo(21.1, 10.0, 21.7, 11.3, 21.1, 13.4)
        path.lineTo(19.6, 19.1)
        path.cubicTo(19.2, 20.7, 18.1, 21.5, 16.2, 21.5)
        path.lineTo(8.4, 21.5)
        path.quadTo(6.8, 21.5, 6.0, 20.2)
        path.lineTo(6.0, 12.0)
        painter.drawRoundedRect(QRectF(2.4, 12.1, 3.6, 9.4), 1.1, 1.1)
    else:  # Side-view pinch, following the supplied hand-pose reference.
        # Bent index above, horizontal thumb below, fingers curled inside.
        # Each fingertip has a rounded return into its own continuous outline.
        detail_pen = QPen(painter.pen())
        detail_pen.setWidthF(1.4)
        painter.setPen(detail_pen)
        path.moveTo(1.2, 17.8)
        path.quadTo(3.0, 16.9, 3.8, 15.8)
        path.cubicTo(4.9, 12.6, 5.3, 8.4, 8.0, 6.5)
        path.cubicTo(10.1, 5.0, 13.3, 4.4, 15.3, 4.8)
        path.cubicTo(17.5, 5.5, 20.3, 8.0, 22.0, 10.0)
        path.cubicTo(23.0, 11.3, 21.7, 12.1, 20.6, 11.2)
        path.lineTo(17.0, 8.7)
        path.quadTo(16.0, 8.0, 15.0, 8.0)
        path.cubicTo(13.7, 9.0, 11.0, 8.9, 10.0, 10.6)
        path.cubicTo(9.3, 11.8, 9.5, 13.6, 11.0, 14.8)
        path.cubicTo(14.3, 14.2, 18.5, 13.4, 21.2, 13.5)
        path.cubicTo(23.1, 13.5, 23.0, 15.6, 21.3, 16.1)
        path.lineTo(14.0, 18.3)
        path.cubicTo(10.7, 19.4, 8.2, 20.5, 5.8, 20.7)
        path.lineTo(1.2, 22.0)
        path.closeSubpath()

        # Folded middle finger, anchored between index and thumb.
        path.moveTo(15.0, 8.0)
        path.cubicTo(14.6, 9.8, 15.2, 11.4, 14.4, 13.0)
        path.cubicTo(13.7, 14.3, 11.9, 14.6, 11.4, 13.2)
        path.quadTo(11.0, 11.9, 12.1, 10.6)

    painter.drawPath(path)


def draw_icon(painter: QPainter, name: str, rect: QRectF, color: str | QColor = "#64748B") -> None:
    """Draw one icon inside rect, restoring every caller painter setting."""
    if rect.width() <= 0 or rect.height() <= 0:
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    side = min(rect.width(), rect.height())
    painter.translate(rect.x() + (rect.width() - side) / 2, rect.y() + (rect.height() - side) / 2)
    painter.scale(side / 24, side / 24)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(color), 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if name == "thumbsup":
        name = "thumbs_up"
    if name in {"palm", "fist", "point", "pinch", "victory", "three", "thumbs_up"}:
        _hand(painter, name)
    elif name in {"gestures", "hand"}:
        _hand(painter, "palm")
    elif name == "two_v":
        painter.save()
        painter.translate(12, 5)
        painter.scale(.5, .65)
        _hand(painter, "victory")
        painter.restore()
        painter.save()
        painter.translate(12, 5)
        painter.scale(-.5, .65)
        _hand(painter, "victory")
        painter.restore()
    elif name == "two_hands":
        painter.save()
        painter.translate(0.0, 9.0)
        painter.scale(.48, .48)
        _hand(painter, "pinch")
        painter.restore()
        painter.save()
        painter.translate(24.0, 9.0)
        painter.scale(-.48, .48)
        _hand(painter, "pinch")
        painter.restore()
        _path(painter, (9, 3.5), (7, 5.5), (9, 7.5))
        _path(painter, (15, 3.5), (17, 5.5), (15, 7.5))
        _path(painter, (7.5, 5.5), (16.5, 5.5))
    elif name in {"control", "monitor"}:
        painter.drawRoundedRect(QRectF(2.5, 3.5, 19, 13.5), 2, 2)
        _path(painter, (8, 21), (16, 21))
        _path(painter, (12, 17), (12, 21))
        _path(painter, (9, 9), (11, 11), (15, 7))
    elif name == "practice":
        painter.drawEllipse(QPointF(12, 12), 8.7, 8.7)
        painter.drawEllipse(QPointF(12, 12), 4.6, 4.6)
        painter.drawEllipse(QPointF(12, 12), .7, .7)
        _path(painter, (12, 1.5), (12, 4))
        _path(painter, (12, 20), (12, 22.5))
        _path(painter, (1.5, 12), (4, 12))
        _path(painter, (20, 12), (22.5, 12))
    elif name == "settings":
        for x, y in ((5, 8), (12, 16), (19, 10)):
            _path(painter, (x, 3), (x, y - 2))
            _path(painter, (x, y + 2), (x, 21))
            painter.drawEllipse(QPointF(x, y), 2, 2)
    elif name == "camera":
        path = QPainterPath()
        path.moveTo(4.5, 7)
        path.lineTo(7.2, 7)
        path.lineTo(9, 4.5)
        path.lineTo(15, 4.5)
        path.lineTo(16.8, 7)
        path.lineTo(19.5, 7)
        path.quadTo(21.5, 7, 21.5, 9)
        path.lineTo(21.5, 18)
        path.quadTo(21.5, 20, 19.5, 20)
        path.lineTo(4.5, 20)
        path.quadTo(2.5, 20, 2.5, 18)
        path.lineTo(2.5, 9)
        path.quadTo(2.5, 7, 4.5, 7)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(12, 13.4), 3.6, 3.6)
    elif name == "stop":
        painter.drawRoundedRect(QRectF(5, 5, 14, 14), 2.3, 2.3)
    elif name == "play":
        _path(painter, (7, 4), (20, 12), (7, 20), (7, 4))
    elif name == "browser":
        painter.drawRoundedRect(QRectF(2.5, 3.5, 19, 17), 2, 2)
        _path(painter, (3, 8.5), (21, 8.5))
        painter.drawEllipse(QPointF(6, 6), .35, .35)
        painter.drawEllipse(QPointF(9, 6), .35, .35)
        _path(painter, (7, 13), (11, 13))
        _path(painter, (7, 16.5), (17, 16.5))
    elif name == "image":
        painter.drawRoundedRect(QRectF(3, 3, 18, 18), 2.4, 2.4)
        painter.drawEllipse(QPointF(8, 8), 1.6, 1.6)
        _path(painter, (3.5, 17), (8.7, 12), (12.1, 15), (15.4, 10.6), (20.5, 16.8))
    elif name in {"capture", "expand"}:
        _path(painter, (9, 3), (3, 3), (3, 9))
        _path(painter, (15, 3), (21, 3), (21, 9))
        _path(painter, (3, 15), (3, 21), (9, 21))
        _path(painter, (15, 21), (21, 21), (21, 15))
        if name == "capture":
            painter.drawRoundedRect(QRectF(8, 8, 8, 8), 1.4, 1.4)
    elif name in {"chevron_right", "chevron_left", "chevron_down"}:
        if name == "chevron_right":
            _path(painter, (9, 6), (15, 12), (9, 18))
        elif name == "chevron_left":
            _path(painter, (15, 6), (9, 12), (15, 18))
        else:
            _path(painter, (6, 9), (12, 15), (18, 9))
    elif name == "check":
        _path(painter, (5, 12), (10, 17), (19, 7))
    elif name in {"info", "help"}:
        painter.drawEllipse(QPointF(12, 12), 9, 9)
        _path(painter, (12, 10.8), (12, 17))
        painter.drawEllipse(QPointF(12, 7.4), .4, .4)
    elif name == "close":
        _path(painter, (6, 6), (18, 18))
        _path(painter, (6, 18), (18, 6))
    elif name == "mouse":
        painter.drawRoundedRect(QRectF(6, 2.5, 12, 19), 6, 6)
        _path(painter, (12, 3), (12, 10))
        _path(painter, (6.5, 10), (17.5, 10))
    elif name == "scroll":
        _path(painter, (8, 6), (12, 2), (16, 6))
        _path(painter, (12, 2), (12, 22))
        _path(painter, (8, 18), (12, 22), (16, 18))
    elif name == "refresh":
        path = QPainterPath()
        path.moveTo(19.4, 8.2)
        path.cubicTo(16.7, 1.5, 6.5, 1.5, 3.8, 8.3)
        path.cubicTo(1, 15.2, 6.5, 22.8, 13.8, 20.7)
        path.cubicTo(17.0, 19.9, 19.1, 17.9, 20.0, 15.1)
        painter.drawPath(path)
        _path(painter, (19.8, 3), (19.8, 8.7), (14.2, 8.7))
    else:
        painter.drawEllipse(QPointF(12, 12), 8, 8)
        painter.drawEllipse(QPointF(12, 12), 2, 2)
    painter.restore()


def icon(name: str, color: str = "#64748B", size: int = 20) -> QIcon:
    """Return a crisp multi-resolution QIcon (requires an active QApplication)."""
    size = max(1, int(size))
    result = QIcon()
    for scale in (1, 2, 3):
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        draw_icon(painter, name, QRectF(0, 0, size, size), color)
        painter.end()
        result.addPixmap(pixmap)
    return result


class IconWidget(QWidget):
    """Fixed-size vector icon for layout-based badges and gesture cards."""

    def __init__(self, name: str, color: str = "#64748B", size: int = 24, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = name
        self._color = color
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName(name)

    def sizeHint(self) -> QSize:
        return self.size()

    def set_name(self, name: str) -> None:
        if name != self._name:
            self._name = name
            self.update()

    def set_color(self, color: str) -> None:
        if color != self._color:
            self._color = color
            self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        draw_icon(painter, self._name, QRectF(self.rect()), self._color)
