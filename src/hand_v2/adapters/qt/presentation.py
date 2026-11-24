"""HAND visual components. No gesture, command, or persistence logic."""
from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QLabel, QPushButton, QFrame, QVBoxLayout, QHBoxLayout, QComboBox,
    QSizePolicy, QWidget,
)
from .icons import IconWidget, draw_icon, icon


def label(text='', name='', wrap=True):
    widget = QLabel(text)
    widget.setWordWrap(wrap)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, callback, name='', glyph=''):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setAccessibleName(text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(callback)
    if glyph:
        widget.setIcon(icon(glyph, '#ffffff' if name == 'Primary' else '#af4141' if name == 'Stop' else '#64748b', 18))
        widget.setIconSize(QSize(18, 18))
    return widget


def card():
    frame = QFrame()
    frame.setObjectName('Card')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 17, 18, 17)
    layout.setSpacing(12)
    return frame, layout


def divider():
    frame = QFrame()
    frame.setObjectName('Divider')
    return frame


def section(layout, title, glyph):
    row = QHBoxLayout()
    row.setSpacing(9)
    row.addWidget(IconWidget(glyph, '#087f76', 20))
    row.addWidget(label(title, 'SectionTitle'), 1)
    layout.addLayout(row)


def heading(layout, title, subtitle):
    group = QVBoxLayout()
    group.setSpacing(5)
    group.addWidget(label(title, 'Title'))
    group.addWidget(label(subtitle, 'Muted'))
    layout.addLayout(group)
    layout.addSpacing(5)


class SelectBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        draw_icon(painter, 'chevron_down', QRectF(self.width()-25, (self.height()-15)/2, 15, 15), '#64748b' if self.isEnabled() else '#a0adba')
        painter.end()


class ModeButton(QPushButton):
    def __init__(self, title, detail, glyph):
        super().__init__()
        self.setObjectName('ModeButton')
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(detail)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(15, 10, 12, 10)
        row.setSpacing(11)
        self.glyph = IconWidget(glyph, size=23)
        row.addWidget(self.glyph)
        text = QVBoxLayout()
        text.setSpacing(3)
        self.caption = label(title, 'SectionTitle', False)
        text.addWidget(self.caption)
        text.addWidget(label(detail, 'Small', False))
        row.addLayout(text, 1)
        self.mark = IconWidget('check', '#087f76', 17)
        row.addWidget(self.mark)
        for child in self.findChildren(QWidget):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.toggled.connect(self._selection_changed)
        self._selection_changed(False)

    def _selection_changed(self, selected):
        self.glyph.set_color('#087f76' if selected else '#64748b')
        self.mark.setVisible(selected)
        self.caption.setStyleSheet('color:#087f76;' if selected else '')


class PreviewLabel(QLabel):
    """Preserve QLabel's text/pixmap API with HAND's rounded empty state."""
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMinimumSize(220, 150)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('카메라 미리보기')

    def sizeHint(self):
        return QSize(620, 350)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(QColor('#e1e7ed'), 1))
        painter.setBrush(QColor('#f5f7fa'))
        painter.drawRoundedRect(bounds, 14, 14)
        pixmap = self.pixmap()
        if pixmap and not pixmap.isNull():
            clip = QPainterPath()
            clip.addRoundedRect(bounds.adjusted(1, 1, -1, -1), 13, 13)
            painter.setClipPath(clip)
            size = pixmap.size().scaled(self.size()-QSize(4, 4), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF((self.width()-size.width())/2, (self.height()-size.height())/2, size.width(), size.height())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        else:
            compact = self.height() < 220 or self.width() < 360
            badge_size, icon_size = (46, 26) if compact else (76, 38)
            top = bounds.center().y() - (80 if compact else 110)
            badge = QRectF(bounds.center().x()-badge_size/2, top, badge_size, badge_size)
            painter.setPen(QPen(QColor('#dfebe9'), 1))
            painter.setBrush(QColor('#edf6f4'))
            painter.drawRoundedRect(badge, 16, 16)
            draw_icon(painter, 'camera', QRectF(badge.center().x()-icon_size/2, badge.center().y()-icon_size/2, icon_size, icon_size), '#087f76')
            parts = self.text().split('\n\n', 1)
            font = painter.font()
            font.setPixelSize(13 if compact else 17)
            font.setBold(True)
            painter.setFont(font); painter.setPen(QColor('#172b3a'))
            title_rect = QRectF(bounds.x()+18, badge.bottom()+17, bounds.width()-36, 38)
            painter.drawText(title_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, parts[0])
            if len(parts) > 1:
                font.setPixelSize(11 if compact else 12); font.setBold(False)
                painter.setFont(font); painter.setPen(QColor('#64748b'))
                painter.drawText(QRectF(bounds.x()+18, title_rect.bottom()+5, bounds.width()-36, bounds.bottom()-title_rect.bottom()-8), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, parts[1])
        painter.end()
