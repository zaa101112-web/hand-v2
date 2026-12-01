import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QSize, QEvent, QRect
from PySide6.QtGui import QGuiApplication, QPainter, QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QFrame

from hand_v2.domain.models import ExecutionMode
from .control_status import control_status
from .theme import STYLE
from .presentation import label, divider
from .icons import icon, IconWidget
from .guide_content import GUIDE_GROUPS


class MiniPanel(QWidget):
    def __init__(self, controller, open_main, main_window=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.controller = controller
        self._open_main = open_main
        self._main_window = main_window
        self._drag_offset = None
        self._resize_start = None
        self._view_sizes = {}
        self.has_user_position = False
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle('HAND v2 상태')
        self.setMinimumWidth(330)
        self.resize(330,1)
        self.setMouseTracking(True)
        self.setToolTip('가장자리 또는 모서리를 마우스로 끌어 크기 조절')
        self.setObjectName('MiniRoot'); self.setStyleSheet(STYLE)
        layout=QVBoxLayout(self); layout.setContentsMargins(16,14,16,14); layout.setSpacing(12)
        header=QHBoxLayout()
        self.drag_handle=label('HAND','SectionTitle')
        self.drag_handle.setCursor(Qt.CursorShape.OpenHandCursor)
        self.drag_handle.setToolTip('마우스로 드래그하여 작은 상태창 이동')
        self.drag_handle.setAccessibleName('작은 상태창 이동')
        self.drag_handle.setAccessibleDescription('상단을 마우스 왼쪽 버튼으로 누른 채 끌어 이동합니다.')
        self.drag_handle.installEventFilter(self)
        header.addWidget(self.drag_handle,1)
        self.close_button=QPushButton()
        self.close_button.setIcon(icon('close',size=16))
        self.close_button.setIconSize(QSize(16,16))
        self.close_button.setFixedSize(28,28)
        self.close_button.setStyleSheet('QPushButton {padding:0;min-height:0;border:none;} QPushButton:hover {background:#fff0f0;}')
        self.close_button.setAccessibleName('작은 상태창 닫기')
        self.close_button.setToolTip('작은 상태창 닫기 · 제어는 유지됩니다')
        self.close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.hide)
        header.addWidget(self.close_button)
        layout.addLayout(header); layout.addWidget(divider())
        self.status=QLabel();self.status.setWordWrap(True);layout.addWidget(self.status)
        self.candidate=label('','Muted');layout.addWidget(self.candidate)
        self.last=label('최근 실행: 없음','Muted');self.last.setWordWrap(True);layout.addWidget(self.last)
        row=QHBoxLayout()
        self.stop_button=QPushButton('중단');self.stop_button.clicked.connect(lambda:controller.stop('작은 상태창 중단'))
        self.continue_button=QPushButton('계속');self.continue_button.clicked.connect(controller.ack_confirmation)
        self.main_button=QPushButton('메인 열기');self.main_button.clicked.connect(self._toggle_main)
        self.stop_button.setObjectName('Stop');self.stop_button.setIcon(icon('stop','#af4141',16))
        self.continue_button.setObjectName('Primary')
        for button in (self.stop_button,self.continue_button,self.main_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus);row.addWidget(button)
        layout.addLayout(row)
        self.guide_button=QPushButton('손동작 안내')
        self.guide_button.setIcon(icon('chevron_down',size=16))
        self.guide_button.setAccessibleName('손동작 안내 펼치기 또는 접기')
        self.guide_button.setCheckable(True)
        self.guide_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.guide_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.guide_button.toggled.connect(self._toggle_guide)
        layout.addWidget(self.guide_button)
        self.guide_scroll=QScrollArea()
        self.guide_scroll.setWidgetResizable(True)
        self.guide_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.guide_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.guide_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.guide_scroll.verticalScrollBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.guide_scroll.setAccessibleName('작은 상태창 손동작 안내 목록')
        guide=QWidget(); guide_layout=QVBoxLayout(guide)
        guide_layout.setContentsMargins(0,4,8,8); guide_layout.setSpacing(12)
        self.guide_rows=[]
        for title,rows in GUIDE_GROUPS:
            guide_layout.addWidget(label(title,'FieldLabel'))
            for glyph,gesture,action,detail in rows:
                entry=QHBoxLayout(); entry.setSpacing(10)
                entry.addWidget(IconWidget(glyph,'#087f76',25),0,Qt.AlignmentFlag.AlignTop)
                text=QVBoxLayout(); text.setSpacing(4)
                text.addWidget(label(action,'FieldLabel'))
                text.addWidget(label(gesture,'Muted'))
                description=label(detail,'Small'); text.addWidget(description)
                self.guide_rows.append(description)
                entry.addLayout(text,1); guide_layout.addLayout(entry)
            guide_layout.addWidget(divider())
        guide_layout.addWidget(label('일반 모드: 손을 펼쳐 준비. 3회 연속: 끝점에서 잠깐 멈춰 준비. 손을 내리면 연속 세션은 종료됩니다.','Muted'))
        self.guide_scroll.setWidget(guide)
        self.guide_scroll.setMinimumHeight(80)
        self.guide_scroll.hide(); layout.addWidget(self.guide_scroll,1)
        self.render_state(controller.state)
        if self._main_window is not None:
            self._main_window.installEventFilter(self)
        self._sync_main_button()

    def _main_is_open(self):
        return (self._main_window is not None and self._main_window.isVisible()
                and not self._main_window.isMinimized())

    def _sync_main_button(self):
        opened=self._main_is_open()
        text='메인 닫기' if opened else '메인 열기'
        self.main_button.setText(text)
        self.main_button.setAccessibleName(text)
        self.main_button.setToolTip('메인 창만 최소화합니다. 손동작 제어는 유지됩니다.' if opened
                                   else '메인 창을 다시 엽니다.')

    def _toggle_main(self):
        # Minimize only; closeEvent would stop the camera and shut down the app.
        if self._main_is_open():
            self._main_window.showMinimized()
        else:
            self._open_main()
        self._sync_main_button()

    def eventFilter(self, watched, event):
        if watched is self._main_window and event.type() in (
                QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.WindowStateChange):
            self._sync_main_button()
        if watched is self.drag_handle:
            if event.type()==QEvent.Type.MouseButtonPress and event.button()==Qt.MouseButton.LeftButton:
                self._drag_offset=event.globalPosition().toPoint()-self.pos()
                self.drag_handle.setCursor(Qt.CursorShape.ClosedHandCursor)
                return True
            if event.type()==QEvent.Type.MouseMove and self._drag_offset is not None:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self._move_drag(event.globalPosition().toPoint())
                else:
                    self._end_drag()
                return True
            if event.type()==QEvent.Type.MouseButtonRelease and event.button()==Qt.MouseButton.LeftButton:
                if self._drag_offset is not None:
                    self._move_drag(event.globalPosition().toPoint())
                self._end_drag()
                return True
            if event.type()==QEvent.Type.UngrabMouse:
                self._end_drag()
        return super().eventFilter(watched,event)

    def _move_drag(self, global_position):
        # Physical UI dragging only: no controller calls, OS input, or activation.
        screen=QGuiApplication.screenAt(global_position) or self.screen()
        bounds=screen.availableGeometry()
        position=global_position-self._drag_offset
        x=max(bounds.left(),min(position.x(),bounds.right()-self.width()+1))
        y=max(bounds.top(),min(position.y(),bounds.bottom()-self.height()+1))
        if x!=self.x() or y!=self.y():
            self.move(x,y)
            self.has_user_position=True

    def _end_drag(self):
        self._drag_offset=None
        self.drag_handle.setCursor(Qt.CursorShape.OpenHandCursor)

    def hideEvent(self,event):
        self._end_drag()
        self._resize_start=None
        self.unsetCursor()
        super().hideEvent(event)

    def _resize_edges(self,position):
        margin=8
        edges=Qt.Edge(0)
        if position.x()<margin: edges|=Qt.Edge.LeftEdge
        elif position.x()>=self.width()-margin: edges|=Qt.Edge.RightEdge
        if position.y()<margin: edges|=Qt.Edge.TopEdge
        elif position.y()>=self.height()-margin: edges|=Qt.Edge.BottomEdge
        return edges

    def _resize_cursor(self,edges):
        horizontal=edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge)
        vertical=edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge)
        if horizontal and vertical:
            same=(bool(edges & Qt.Edge.LeftEdge)==bool(edges & Qt.Edge.TopEdge))
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if same else Qt.CursorShape.SizeBDiagCursor)
        elif horizontal: self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif vertical: self.setCursor(Qt.CursorShape.SizeVerCursor)
        else: self.unsetCursor()

    def mousePressEvent(self,event):
        edges=self._resize_edges(event.position().toPoint())
        if event.button()==Qt.MouseButton.LeftButton and edges:
            self._resize_start=(edges,event.globalPosition().toPoint(),self.geometry(),
                                self.screen().availableGeometry())
            self._resize_cursor(edges)
            event.accept()
            return
        super().mousePressEvent(event)

    def _resize_drag(self,position):
        # Only this Qt window changes; no controller calls, OS input or activation.
        edges,start,rect,bounds=self._resize_start
        delta=position-start
        left,right,top,bottom=rect.left(),rect.right(),rect.top(),rect.bottom()
        minimum=self.minimumSize().expandedTo(self.minimumSizeHint())
        if edges & Qt.Edge.LeftEdge:
            left=max(bounds.left(),min(left+delta.x(),right-minimum.width()+1))
        if edges & Qt.Edge.RightEdge:
            right=min(bounds.right(),max(right+delta.x(),left+minimum.width()-1))
        if edges & Qt.Edge.TopEdge:
            top=max(bounds.top(),min(top+delta.y(),bottom-minimum.height()+1))
        if edges & Qt.Edge.BottomEdge:
            bottom=min(bounds.bottom(),max(bottom+delta.y(),top+minimum.height()-1))
        self.setGeometry(QRect(left,top,right-left+1,bottom-top+1))
        self._view_sizes[self.guide_button.isChecked()]=self.size()
        self.has_user_position=True

    def mouseMoveEvent(self,event):
        if self._resize_start is not None:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self._resize_drag(event.globalPosition().toPoint())
                event.accept()
                return
            self._resize_start=None
        self._resize_cursor(self._resize_edges(event.position().toPoint()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self._resize_start is not None:
            self._resize_drag(event.globalPosition().toPoint())
            self._resize_start=None
            self._resize_cursor(self._resize_edges(event.position().toPoint()))
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self,event):
        if self._resize_start is None: self.unsetCursor()
        super().leaveEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        painter=QPainter(self)
        painter.setPen(QColor('#8ba7a3'))
        for offset in (4,7,10):
            painter.drawLine(self.width()-offset,self.height()-4,
                             self.width()-4,self.height()-offset)

    def _toggle_guide(self, expanded):
        # Display-only: never call the controller or activate a foreground window.
        self._view_sizes[not expanded]=self.size()
        self.guide_button.setText('손동작 안내 접기' if expanded else '손동작 안내')
        self.guide_button.setIcon(icon('gestures' if expanded else 'chevron_down',size=16))
        self.guide_scroll.setVisible(expanded)
        self._fit_to_screen(keep_width=True)

    def _fit_to_screen(self,keep_width=False):
        bounds=self.screen().availableGeometry()
        expanded=self.guide_button.isChecked()
        self.setMinimumHeight(0)
        self.layout().invalidate(); self.layout().activate()
        minimum=self.layout().minimumSize().height()
        self.setMinimumHeight(minimum)
        default_height=(self._view_sizes.get(False,QSize(330,minimum)).height()+412
                        if expanded else self.layout().sizeHint().height())
        requested=self._view_sizes.get(expanded,QSize(self.width(),default_height))
        width=self.width() if keep_width else requested.width()
        self.resize(max(330,min(width,bounds.width())),
                    max(minimum,min(requested.height(),bounds.height())))
        self.move(max(bounds.left(),min(self.x(),bounds.right()-self.width()+1)),
                  max(bounds.top(),min(self.y(),bounds.bottom()-self.height()+1)))

    def render_state(self, state):
        self.status.setText('HAND · '+control_status(state)+
                            (' · '+', '.join(sorted(state.blocked_reasons)) if state.blocked_reasons else ''))
        self.candidate.setText(state.last_candidate)
        self.continue_button.setEnabled(state.confirmation_pending and state.snipping_stage!='REQUESTED')
        if state.last_execution:
            self.last.setText('최근 실행: '+state.last_execution.status.value+' · '+state.last_execution.reason)

    def showEvent(self,event):
        if self.controller.state.execution_mode==ExecutionMode.REAL:
            from hand_v2.adapters.windows.native import bind
            user=ctypes.WinDLL('user32',use_last_error=True)
            get_style=bind(user,'GetWindowLongPtrW',[wintypes.HWND,ctypes.c_int],ctypes.c_ssize_t)
            set_style=bind(user,'SetWindowLongPtrW',[wintypes.HWND,ctypes.c_int,ctypes.c_ssize_t],ctypes.c_ssize_t)
            hwnd=int(self.winId())
            set_style(hwnd,-20,get_style(hwnd,-20) | 0x08000000 | 0x00000080)  # NOACTIVATE, TOOLWINDOW
        super().showEvent(event)
        self._sync_main_button()
        self._fit_to_screen()

    def nativeEvent(self,event_type,message):
        msg=wintypes.MSG.from_address(int(message))
        if msg.message==0x0021:  # WM_MOUSEACTIVATE: allow the click without activating.
            return True,3  # MA_NOACTIVATE
        return super().nativeEvent(event_type,message)
