from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut,QImage,QPixmap,QPainter,QPen,QColor
from PySide6.QtWidgets import (QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QStackedWidget, QScrollArea, QComboBox,QCheckBox,QFileDialog)

from hand_v2.domain.models import Activation, ExecutionMode, Gesture, GestureEvent, Mode, Status
from .controller_bridge import ControllerBridge
from .control_status import control_status
from .fonts import ensure_readable_fonts


from .theme import STYLE
from .presentation import (label, button, card, divider, section, heading,
                           SelectBox, ModeButton, PreviewLabel)
from .icons import IconWidget, icon
from .guide_content import GUIDE_GROUPS
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QSizePolicy


class MainWindow(QMainWindow):
    def __init__(self, runtime):
        super().__init__()
        ensure_readable_fonts()
        self.runtime = runtime
        self.controller = runtime.controller
        self._closing=False
        self._close_started=None
        self._practice_requested=False
        self.setWindowTitle("HAND v2 — 손동작 단축키 제어")
        self.resize(1280,860)
        self.setMinimumSize(800,600)
        self.setStyleSheet(STYLE)
        self._build()
        self.hotkey=None
        self.shutdown_ok=True
        from .mini_panel import MiniPanel
        self.mini_panel=MiniPanel(self.controller,self.open_main,self)
        from .capture_ui import CaptureUi
        self.capture_ui=CaptureUi(self,runtime)
        self.capture_shortcut=QShortcut(QKeySequence('Ctrl+Shift+S'),self)
        self.capture_shortcut.activated.connect(runtime.workspace.request_capture)
        self._dialog_request=None
        if runtime.controller.state.execution_mode==ExecutionMode.REAL:
            from hand_v2.adapters.windows.hotkey import GlobalStopHotkey
            self.hotkey=GlobalStopHotkey(int(self.winId()),lambda:runtime.stop('전역 F8'),runtime.foreground.native)
            self.banner.setText('카메라를 켜고 V를 0.6초 유지해 시작하세요. '+
                                ('전역 F8 중단 사용 가능' if self.hotkey.registered else 'F8 등록 실패 · 중단 버튼/숫자 3을 사용하세요'))
        self.bridge = ControllerBridge(self)
        self.bridge.state_changed.connect(self.render_state)
        runtime.ui.listener = self.bridge.render_state
        runtime.preview_listener=self.render_preview
        self.render_state(self.controller.state)
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self.escape = QShortcut(QKeySequence("Escape"),self)
        self.escape.activated.connect(lambda:runtime.stop("Esc"))
        self.camera_combo.setCurrentIndex(runtime.camera_index)
        self.preview_checkbox.setChecked(runtime.preview_enabled)

    def _build(self):
        root = QWidget(); root.setObjectName('Root')
        self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        header = QFrame(); header.setObjectName('Header')
        head = QHBoxLayout(header); head.setContentsMargins(24,15,24,15); head.setSpacing(12)
        head.addWidget(label('HAND','Logo',False))
        head.addWidget(label('손동작 단축키 제어','Muted',False)); head.addStretch(1)
        self.state_label = label('제어 대기','StatusPill',False); head.addWidget(self.state_label)
        self.camera_button = button('카메라 켜기',self.toggle_camera,'Primary','camera')
        self.camera_button.setMinimumWidth(125); head.addWidget(self.camera_button)
        self.stop_button = button('중단  F8',lambda:self.runtime.stop('중단 버튼'),'Stop','stop')
        head.addWidget(self.stop_button); outer.addWidget(header)
        body = QHBoxLayout(); body.setSpacing(0); outer.addLayout(body,1)
        sidebar=QFrame(); sidebar.setObjectName('Sidebar'); sidebar.setFixedWidth(180)
        nav=QVBoxLayout(sidebar); nav.setContentsMargins(12,25,12,17); nav.setSpacing(8)
        nav.addWidget(label('  작업 공간','Small')); nav.addSpacing(5)
        self.nav_buttons={}
        for key,title,glyph in (('control','제어 화면','control'),('guide','손동작 안내','gestures'),('practice','연습하기','practice'),('settings','환경설정','settings')):
            b=button(title,lambda checked=False,k=key:self.select_page(k),'Nav',glyph)
            b.setIconSize(QSize(19,19)); b.setCheckable(True)
            self.nav_buttons[key]=b; nav.addWidget(b)
        nav.addStretch(1)
        help_panel=QFrame(); help_panel.setObjectName('SoftPanel')
        help_layout=QVBoxLayout(help_panel); help_layout.setContentsMargins(13,14,13,14); help_layout.setSpacing(11)
        help_layout.addWidget(label('시작과 중단','Small'))
        for glyph,text in (('victory','V  ·  시작'),('three','숫자 3  ·  중단')):
            row=QHBoxLayout(); row.setSpacing(8); row.addWidget(IconWidget(glyph,'#087f76',21))
            row.addWidget(label(text),1); help_layout.addLayout(row)
        help_layout.addWidget(label('한 손 주먹 1.5초 · 3회 연속\n손을 내리면 연속만 종료됩니다.','Small'))
        nav.addWidget(help_panel)
        nav.addWidget(button('먼저 연습해 보기',lambda:self.select_page('practice'),'LinkButton','practice'))
        body.addWidget(sidebar)
        content=QWidget(); layout=QVBoxLayout(content)
        layout.setContentsMargins(24,21,24,18); layout.setSpacing(14)
        self.banner=label('개발 시뮬레이션 · 실제 카메라·키 입력·화면 저장 없음','Banner')
        if self.controller.state.execution_mode==ExecutionMode.SIMULATED:
            layout.addWidget(self.banner)
        else:
            self.banner.setObjectName('Small'); self.banner.setWordWrap(False)
            self.statusBar().addWidget(self.banner,1)
        self.pages=QStackedWidget(); layout.addWidget(self.pages,1); body.addWidget(content,1)
        self._page_indices={}
        self._add_page('control',self._control_page())
        self._add_page('guide',self._guide_page())
        from .practice_panel import PracticePanel
        from .settings_panel import SettingsPanel
        self.practice_panel=PracticePanel(self.runtime,self.toggle_camera,self.after_release)
        self.settings_panel=SettingsPanel(self.runtime,self.after_release,self.settings_applied)
        self._add_page('practice',self.practice_panel); self._add_page('settings',self.settings_panel)
        self.select_page('control')

    def _guide_page(self):
        page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(0,0,0,0); layout.setSpacing(14)
        heading(layout,'손동작 안내','일반 모드는 손 펼침으로, 3회 연속 모드는 끝점에서 잠깐 멈춰 다음 동작을 준비합니다.')
        groups=GUIDE_GROUPS
        for title,rows in groups:
            frame,group=card(); section(group,title,'gestures'); group.addWidget(divider())
            for i,(glyph,gesture,action,detail) in enumerate(rows):
                row=QHBoxLayout(); row.setSpacing(14); row.addWidget(IconWidget(glyph,'#087f76',32))
                names=QVBoxLayout(); names.setSpacing(4)
                names.addWidget(label(action,'SectionTitle')); names.addWidget(label(gesture,'Muted'))
                row.addLayout(names,1); row.addWidget(label(detail,'Muted'),2); group.addLayout(row)
                if i<len(rows)-1: group.addWidget(divider())
            layout.addWidget(frame)
        layout.addWidget(label('한 손 주먹 1.5초로 3회 연속을 시작합니다. 쓸 때마다 끝점에서 잠깐 멈추세요. 일반 모드는 손 펼침으로 준비합니다. 손을 내리면 연속만 종료됩니다.','Muted'))
        layout.addStretch(1); return page

    def _add_page(self,key,page):
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(page)
        scroll.setAccessibleDescription(page.accessibleDescription() or key)
        self._page_indices[key]=self.pages.addWidget(scroll)

    def _control_page(self):
        page=QWidget(); v=QVBoxLayout(page); v.setContentsMargins(0,0,0,0); v.setSpacing(13)
        top=QHBoxLayout(); titles=QVBoxLayout(); titles.setSpacing(5)
        titles.addWidget(label('손동작 제어','Title'))
        titles.addWidget(label('일반: V 0.6초 · 최대 3회 연속: 한 손 주먹 1.5초','Muted'))
        top.addLayout(titles,1)
        top.addWidget(button('손동작 보기',lambda:self.select_page('guide'),'LinkButton','chevron_right'),0,Qt.AlignmentFlag.AlignTop)
        v.addLayout(top)
        modes=QHBoxLayout(); modes.setSpacing(10); self.mode_buttons={}
        for mode,title,detail,glyph in ((Mode.BROWSER,'브라우저','페이지 · 탭 · 확대·축소','browser'),(Mode.IMAGE,'이미지·발표','사진 보기 · 넘기기','image')):
            b=ModeButton(title,detail,glyph); b.clicked.connect(lambda checked=False,m=mode:self.select_mode(m))
            modes.addWidget(b,1); self.mode_buttons[mode]=b
        v.addLayout(modes)
        options,options_layout=card(); options_layout.setContentsMargins(14,11,14,10); options_layout.setSpacing(8)
        controls=QHBoxLayout(); controls.setSpacing(9)
        controls.addWidget(label('카메라','Muted',False)); self.camera_combo=SelectBox()
        for index in range(4): self.camera_combo.addItem(f'카메라 {index}',index)
        self.camera_combo.setAccessibleName('카메라 선택'); controls.addWidget(self.camera_combo)
        self.preview_checkbox=QCheckBox('미리보기'); self.preview_checkbox.setChecked(True)
        self.preview_checkbox.toggled.connect(self.toggle_preview); controls.addWidget(self.preview_checkbox)
        controls.addStretch(1)
        controls.addWidget(button('영역 캡처 · Ctrl+Shift+S',self.runtime.workspace.request_capture,'','capture'))
        options_layout.addLayout(controls)
        target=QHBoxLayout(); target.setSpacing(7); target.addWidget(IconWidget('browser',size=14))
        self.target_label=label('가상 Chrome 대상','Small'); target.addWidget(self.target_label,1)
        options_layout.addLayout(target); v.addWidget(options)
        area=QHBoxLayout(); area.setSpacing(15)
        work=QWidget(); work_layout=QVBoxLayout(work); work_layout.setContentsMargins(0,0,0,0); work_layout.setSpacing(9)
        self.workspace_title=label('카메라 미리보기','SectionTitle'); work_layout.addWidget(self.workspace_title)
        self.preview_label=PreviewLabel('카메라를 켜 주세요\n\n상단의 카메라 켜기를 누르면\n이곳에서 손동작을 확인할 수 있어요.')
        self.preview_label.setMinimumHeight(245); work_layout.addWidget(self.preview_label,1)
        from .image_panel import ImagePanel
        self.image_panel=ImagePanel(self.runtime.workspace,self.open_images)
        work_layout.addWidget(self.image_panel,1); self.image_panel.hide(); area.addWidget(work,3)
        side=QWidget(); side.setMinimumWidth(215); side.setMaximumWidth(244)
        side_layout=QVBoxLayout(side); side_layout.setContentsMargins(0,0,0,0); side_layout.setSpacing(10)
        self.small_preview=PreviewLabel('카메라 미리보기'); self.small_preview.setMinimumSize(215,135)
        self.small_preview.setMaximumHeight(155); self.small_preview.hide(); side_layout.addWidget(self.small_preview)
        feedback,f=card(); f.setSpacing(11); f.addWidget(label('현재 동작','Muted'))
        f.addWidget(IconWidget('victory','#087f76',34))
        self.gesture_label=label('손동작 대기','Value'); f.addWidget(self.gesture_label)
        f.addWidget(label('일반: 손 펼침 · 연속: 끝점에서 잠깐 멈춤','Muted'))
        f.addWidget(divider()); f.addWidget(label('최근 명령','Muted'))
        self.command_label=label('명령 대기','CommandValue'); f.addWidget(self.command_label)
        self.detail_label=label('실제 키 입력은 보내지 않습니다.','Muted'); f.addWidget(self.detail_label)
        self.reason_label=label('','Muted'); f.addStretch(1); f.addWidget(self.reason_label)
        side_layout.addWidget(feedback,1); area.addWidget(side,1); v.addLayout(area,1)
        v.addWidget(label('검지 좌우로 이동   ·   V로 탭·페이지 이동   ·   양손 OK로 확대·축소','Muted'))
        self.capture_notice=label('확인 버튼 또는 Enter를 눌렀을 때 현재 화면을 저장합니다.','Small')
        v.addWidget(self.capture_notice)
        footer=QHBoxLayout(); self.camera_info=label('카메라 꺼짐','Small'); footer.addWidget(self.camera_info,1)
        footer.addWidget(button('작은 상태창',self.show_mini_panel,'LinkButton')); v.addLayout(footer)
        self.start_button=button('V 시작 예시',lambda:self._simulate(Gesture.START),'Primary')
        self.neutral_button=button('자세 해제 예시',lambda:self.controller.neutral(True))
        self.back_button=button('검지 왼쪽 쓸기',lambda:self._simulate(Gesture.LEFT))
        row=QHBoxLayout(); row.addWidget(self.start_button); row.addWidget(self.neutral_button); row.addWidget(self.back_button)
        row.addWidget(button('대상 창 변경 예시',self._toggle_target)); v.addLayout(row)
        extra=QHBoxLayout(); self.gesture_combo=SelectBox()
        for gesture in Gesture:self.gesture_combo.addItem(f'{gesture.value} · {gesture.name}',gesture)
        extra.addWidget(self.gesture_combo); extra.addWidget(button('선택한 동작 예시',lambda:self._simulate(self.gesture_combo.currentData())))
        extra.addWidget(button('계속',self.controller.ack_confirmation)); v.addLayout(extra)
        if self.controller.state.execution_mode!=ExecutionMode.SIMULATED:
            for layout in (row,extra):
                for i in range(layout.count()):layout.itemAt(i).widget().setVisible(False)
            self.detail_label.setText('실행 결과는 OS 전송 여부입니다. 페이지 동작은 별도로 확인하세요.')
        return page

    def _sync_workspace(self):
        images=self.controller.state.mode==Mode.IMAGE
        self.image_panel.setVisible(images)
        self.preview_label.setVisible(not images)
        self.small_preview.setVisible(images)
        self.workspace_title.setText('이미지·발표' if images else '카메라 미리보기')

    def select_page(self,key):
        if key!='practice' and (self._practice_requested or self.runtime.practice_runtime):
            self._practice_requested=False;self.runtime.exit_practice()
        self.pages.setCurrentIndex(self._page_indices[key])
        for name,b in self.nav_buttons.items():
            b.setChecked(name==key)
            b.setIcon(icon('gestures' if name=='guide' else name,'#087f76' if name==key else '#64748b',19))
        if key=="practice":
            self.runtime.stop('연습 화면');self._practice_requested=True
        if key=='settings' and hasattr(self,'_dialog_request'):
            self.after_release(self.settings_panel.reload)

    def select_mode(self,mode):
        self.controller.set_mode(mode)
        self._sync_workspace()
        if self.controller.state.mode==Mode.IMAGE:self.image_panel.setFocus()

    def _simulate(self,gesture):
        if self.controller.state.execution_mode!=ExecutionMode.SIMULATED:
            return
        now=self.runtime.clock.now_ms()
        self.controller.show_candidate(f"동작 예시 · {gesture.value}",( "simulated-hand",))
        self.controller.handle(GestureEvent(self.runtime.ids.next_id("event"),gesture,("simulated-hand",),now,now,self.controller.state.context_version,self.controller.state.camera_epoch))
        self.controller.flush_executor()

    def _toggle_target(self):
        fg=self.runtime.foreground
        if fg.snapshot().is_chrome:fg.set_other()
        else:fg.set_chrome()
        self.controller.refresh_target()
        self.render_state(self.controller.state)

    def _tick(self):
        self.runtime.pump()
        self.runtime.scheduler.run_due()
        self.controller.tick()
        if self._practice_requested:self.runtime.enter_practice()
        self.practice_panel.refresh()
        self.capture_ui.tick()
        self._poll_dialog()
        for result,error in self.runtime.image_loader.poll():
            if result:
                self.runtime.workspace.gallery.replace(result.assets)
                self.image_panel.excluded.setText('제외한 파일:\n'+'\n'.join(result.excluded) if result.excluded else '')
                if not result.assets:self.image_panel.excluded.setText('열 수 있는 이미지가 없어 기존 목록을 유지했습니다.\n'+'\n'.join(result.excluded))
            else:self.image_panel.excluded.setText('이미지를 열지 못했습니다: '+error)
        self.image_panel.refresh()
        self._sync_workspace()
        self._render_target()
        if getattr(self.runtime.events,'error',''):
            self.capture_notice.setText('진단 로그 저장을 확인하세요. 제어 상태는 별도로 유지됩니다. '+self.runtime.events.error)
        camera=self.runtime.camera
        running=bool(camera and camera.session is not None)
        self.camera_button.setText('카메라 끄기' if self.runtime.camera_wanted else '카메라 켜기')
        self.camera_combo.setEnabled(not running)
        state=self.controller.state.camera_status
        self.camera_info.setText(f'카메라 연결됨 · {self.runtime.camera_fps:.1f} fps' if state=='CONNECTED' else
                                 '카메라 연결 중…' if state=='CONNECTING' else '카메라 꺼짐 / 연결 확인 필요')
        if self._closing:
            elapsed=self.runtime.clock.now_ms()-self._close_started
            capture=self.runtime.capture_worker
            if capture and capture.busy and elapsed>=5000:
                self.shutdown_ok=False;capture.abort()
            busy=running or bool(capture and capture.busy) or self.runtime.image_loader.busy
            if not busy:self.close()
            elif (running and elapsed>=4500) or elapsed>=10000:
                self.shutdown_ok=False
                from PySide6.QtWidgets import QApplication
                QApplication.instance().exit(2)

    def toggle_camera(self):
        if self.runtime.camera_wanted:
            self.runtime.stop_camera();self.preview_label.clear();self.preview_label.setText('카메라를 껐습니다.');self.small_preview.clear();self.small_preview.setText('카메라를 껐습니다.')
        else:
            if not self.runtime.start_camera(self.camera_combo.currentData(),self.preview_checkbox.isChecked()):
                self.preview_label.setText('카메라를 시작하지 못했습니다. 다른 카메라를 선택하세요.')
        self._tick()

    def after_release(self,callback):
        if self._dialog_request or self.controller.state.dialog_lock or self.controller.state.mode==Mode.CAPTURE:return False
        self.controller.set_dialog_lock(True)
        self._dialog_request=(callback,self.controller.state.context_version,self.runtime.clock.now_ms()+1000)
        return True

    def _poll_dialog(self):
        if not self._dialog_request:return
        callback,context,deadline=self._dialog_request
        if context!=self.controller.state.context_version or self.runtime.clock.now_ms()>deadline:
            self._dialog_request=None;self.controller.set_dialog_lock(False)
            self.capture_notice.setText('입력 해제 확인이 완료되지 않아 요청을 취소했습니다.');return
        if self.controller.state.release_pending:return
        self._dialog_request=None
        try:callback()
        finally:self.controller.set_dialog_lock(False)

    def open_images(self,folder=False):
        def select():
            if folder:
                path=QFileDialog.getExistingDirectory(self,'이미지 폴더 선택');paths=[path] if path else []
            else:paths,_=QFileDialog.getOpenFileNames(self,'이미지 파일 선택','','이미지 (*.png *.jpg *.jpeg *.PNG *.JPG *.JPEG)')
            if paths:
                self.runtime.image_loader.submit(paths);self.image_panel.excluded.setText('이미지를 읽는 중입니다…')
        self.after_release(select)

    def settings_applied(self):
        self.camera_combo.setCurrentIndex(self.runtime.camera_index)
        self.preview_checkbox.setChecked(self.runtime.preview_enabled)

    def toggle_preview(self,enabled):
        self.runtime.set_preview(enabled)
        if not enabled:self.preview_label.clear();self.preview_label.setText('미리보기 꺼짐 · 손동작 인식은 계속됩니다.');self.small_preview.clear();self.small_preview.setText('미리보기 꺼짐')

    def render_preview(self,packet):
        if not self.preview_checkbox.isChecked() or self._closing:return
        frame=packet.frame
        image=QImage(packet.preview_rgb,frame.image_width,frame.image_height,frame.image_width*3,QImage.Format.Format_RGB888).copy().mirrored(True,False)
        painter=QPainter(image);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#20e0b2'),2))
        chains=((0,1,2,3,4),(0,5,6,7,8),(5,9,10,11,12),(9,13,14,15,16),(13,17,18,19,20),(0,17))
        for hand in frame.hands:
            points=[(int((1-p.x)*frame.image_width),int(p.y*frame.image_height)) for p in hand.landmarks]
            for chain in chains:
                for a,b in zip(chain,chain[1:]):painter.drawLine(*points[a],*points[b])
            for x,y in points:painter.drawEllipse(x-3,y-3,6,6)
        painter.end()
        self.preview_label.setPixmap(QPixmap.fromImage(image).scaled(self.preview_label.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        self.small_preview.setPixmap(QPixmap.fromImage(image))
        if self.runtime.practice_runtime:
            target=self.practice_panel.preview
            target.setPixmap(QPixmap.fromImage(image).scaled(target.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))

    def _render_target(self):
        if self.controller.state.mode==Mode.IMAGE:
            self.target_label.setText('이미지·발표 · 앱 내부에서 사진을 넘기고 확대합니다.');return
        if self.controller.state.mode==Mode.CAPTURE:
            self.target_label.setText('캡처 영역 선택 중 · 확인/취소 또는 중단을 사용하세요.');return
        simulated=self.controller.state.execution_mode==ExecutionMode.SIMULATED
        prefix='가상 대상: ' if simulated else '현재 전경: '
        self.target_label.setText(prefix+('Chrome' if self.runtime.foreground.snapshot().is_chrome else '다른 앱 · Chrome를 선택하세요'))

    def show_mini_panel(self):
        if not self.mini_panel.has_user_position:
            screen=self.screen().availableGeometry()
            self.mini_panel.move(screen.right()-350,screen.top()+35)
        self.mini_panel.show()

    def open_main(self):
        # Only this explicit user action is allowed to activate HAND's main window.
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def nativeEvent(self,event_type,message):
        if getattr(self,'hotkey',None):
            from ctypes import wintypes
            msg=wintypes.MSG.from_address(int(message))
            if self.hotkey.dispatch(msg.message,msg.wParam):
                return True,0
        return super().nativeEvent(event_type,message)

    def render_state(self,state):
        self.state_label.setText(control_status(state))
        active=state.activation==Activation.ACTIVE
        if self.state_label.property('active')!=active:
            self.state_label.setProperty('active',active)
            self.state_label.style().unpolish(self.state_label); self.state_label.style().polish(self.state_label)
        self.gesture_label.setText(state.last_candidate)
        for mode,b in self.mode_buttons.items():b.setChecked(mode==state.mode)
        self._render_target()
        self.mini_panel.render_state(state)
        if state.last_execution:
            result=state.last_execution
            titles={Status.SENT:"가상 전송 기록",Status.APPLIED:"앱 내부 적용",Status.BLOCKED:"실행 보류",Status.FAILED:"입력 실패",Status.CANCELLED:"취소"}
            if state.execution_mode==ExecutionMode.REAL:titles[Status.SENT]='OS 키 전송 완료'
            if result.reason.startswith(('SNIPPING_TOOL_','SNIPPING_CAPTURE_','SNIPPING_FULLSCREEN_')):
                titles[Status.SENT]='Windows 캡처 실행 요청'
                titles[Status.FAILED]='캡처 도구 실행 실패'
            self.command_label.setText(titles[result.status])
            reasons={"SIMULATED":"실제 키 입력을 보내지 않은 시뮬레이션입니다.","WAITING":"V로 먼저 시작하세요.","REARM_REQUIRED":"손을 펼쳐 ‘동작 가능’이 되면 다시 쓸어주세요.","TARGET_NOT_CHROME":"Chrome 창을 선택하세요.","TARGET_CHANGED":"대상 창이 바뀌어 전송하지 않았습니다.","NOT_IMPLEMENTED":"이 기능은 아직 구현 중입니다.","INPUT_BLOCKED":"입력 보류 중입니다. 상태를 확인하세요.","DUPLICATE":"같은 동작을 중복 실행하지 않았습니다."}
            reasons.update({'OS_INPUT_SENT':'OS에 키 입력을 전송했습니다. 페이지 동작까지 확인한 결과는 아닙니다.',
                            'SNIPPING_TOOL_REQUESTED':'캡처 도구에서 손을 펼쳐 준비한 뒤 V로 좌우를 쓸면 전체 화면을 한 번 캡처합니다. 직접 영역을 선택할 수도 있습니다.',
                            'SNIPPING_FULLSCREEN_REQUESTED':'전체 화면 캡처를 Windows에 요청했습니다. 결과 확인 후 계속을 누르세요. 파일 저장 완료를 확인한 표시는 아닙니다.',
                            'SNIPPING_CAPTURE_FAILED':'전체 화면 캡처를 요청하지 못했습니다. 캡처 도구를 앞에 두고 손을 펼쳐 다시 시도하세요.',
                            'SNIPPING_CAPTURE_UNAVAILABLE':'현재는 캡처할 수 없습니다. 캡처 도구를 다시 열어 준비하세요.',
                            'TARGET_NOT_SNIPPING_TOOL':'Windows 캡처 도구가 앞에 있을 때만 전체 화면을 캡처합니다. Chrome 탭 이동은 보내지 않았습니다.',
                            'SNIPPING_TOOL_FAILED':'Windows 캡처 도구를 열지 못했습니다. 설치 상태를 확인한 뒤 손을 펼쳐 다시 시도하세요.',
                            'SNIPPING_TOOL_UNAVAILABLE':'연습·재생에서는 Windows 캡처를 열지 않습니다. 진행 중인 작업이 있으면 먼저 마쳐주세요.',
                            'IMAGE_APPLIED':'이미지에 동작을 적용했습니다.',
                            'CAPTURE_ACCEPTED':'캡처 영역을 선택한 뒤 확인 버튼 또는 Enter로 저장하세요.',
                            'APP_ACTION_UNAVAILABLE':'이미지를 먼저 열거나 진행 중인 작업을 마무리하세요.',
                            'PRACTICE_ONLY':'연습 화면에만 적용했습니다. 실제 입력이나 저장은 없습니다.',
                            'KEYBOARD_BUSY':'누르고 있는 키를 놓고 새 동작을 해주세요.',
                            'SENDINPUT_PARTIAL':'키 전송에 실패해 제어를 중단했습니다. 입력 권한 또는 환경을 확인하세요.'})
            self.detail_label.setText(reasons.get(result.reason,result.reason))
        self.reason_label.setText(f"최근 중단: {state.last_stop_reason}" if state.last_stop_reason else "")

    def closeEvent(self,event):
        if not self._closing:
            if self.runtime.shutdown_guard:self.runtime.shutdown_guard.arm(10)
            self._closing=True;self._close_started=self.runtime.clock.now_ms()
            self._practice_requested=False
            self.runtime.stop_camera()
            self.capture_ui.close()
            self.runtime.image_loader.close()
            if self.runtime.practice_runtime:self.runtime.exit_practice()
        if ((self.runtime.camera and self.runtime.camera.session is not None) or
            (self.runtime.capture_worker and self.runtime.capture_worker.busy) or self.runtime.image_loader.busy):
            self.camera_button.setEnabled(False)
            self.camera_info.setText('카메라·캡처·이미지 작업과 입력을 정리하고 있습니다…')
            event.ignore();return
        self.timer.stop()
        self.controller.stop("앱 종료")
        if self.hotkey:self.shutdown_ok=self.hotkey.close() and self.shutdown_ok
        self.mini_panel.close()
        self.shutdown_ok=self.runtime.close() and self.shutdown_ok
        self.runtime.ui.listener=None
        self.runtime.preview_listener=None
        event.accept()
