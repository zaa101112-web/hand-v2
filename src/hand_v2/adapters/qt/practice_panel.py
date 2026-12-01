from PySide6.QtWidgets import QFrame,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox
from hand_v2.domain.models import Gesture,GestureEvent
from hand_v2.application.practice import PracticeProgress

from .presentation import label, button, card, divider, section, heading, SelectBox, PreviewLabel

class PracticePanel(QWidget):
    def __init__(self,runtime,camera_toggle,after_release):
        super().__init__();self.runtime=runtime;self.demo=False;self.after_release=after_release;self.applied=False
        self.setAccessibleDescription('카메라를 사용한 안전한 손동작 연습. 실제 키와 캡처 저장 없음.')
        v=QVBoxLayout(self); v.setContentsMargins(0,0,0,0); v.setSpacing(14)
        heading(v,'연습으로 내 감도 찾기','손동작을 연습하고, 나에게 맞는 쓸기 감도를 확인하세요.')
        self.status=label('실제 키 입력·파일 저장 없이 연습합니다.','Muted'); v.addWidget(self.status)
        work=QHBoxLayout(); work.setSpacing(15); v.addLayout(work)
        left=QVBoxLayout(); left.setSpacing(9); section(left,'카메라 미리보기','camera')
        self.preview=PreviewLabel('카메라를 켜 주세요\n\n손 관절과 인식 문구를 확인할 수 있습니다.')
        self.preview.setMinimumSize(320,260); left.addWidget(self.preview,1)
        row=QHBoxLayout(); left.addLayout(row)
        row.addWidget(button('카메라 켜기 / 끄기',camera_toggle,'Primary','camera'))
        row.addWidget(button('연습 중단',lambda:runtime.stop('연습 중단'),'Stop','stop'))
        work.addLayout(left,3)
        progress,pv=card(); section(pv,'손동작 연습','practice'); pv.addWidget(divider())
        self.tasks=label('','FieldLabel'); pv.addWidget(self.tasks)
        pv.addStretch(1); pv.addWidget(divider()); self.feedback=label('','Muted'); pv.addWidget(self.feedback)
        progress.setMinimumWidth(215); progress.setMaximumWidth(280); work.addWidget(progress,1)
        v.addWidget(label('V 0.6초 → 손 펼침 → 검지 쓸기 → 양손 OK 확대·축소 → 두 주먹 모았다 벌리기 → 숫자 3 0.35초. 일반 모드는 손 펼침, 3회 연속은 한 손 주먹 1.5초로 시작 후 끝점에서 잠깐 멈춤으로 준비하세요.','Muted'))
        examples,ev=card(); section(ev,'가상 동작 예시','play')
        ev.addWidget(label('카메라가 없으면 화면 흐름을 확인할 수 있습니다. 예시는 손 인식 검증으로 세지 않습니다.','Small'))
        demo_row=QHBoxLayout(); ev.addLayout(demo_row); self.gestures=SelectBox()
        for g in Gesture:self.gestures.addItem(g.value+' '+g.name,g)
        demo_row.addWidget(self.gestures,1)
        demo_row.addWidget(button('가상 동작 예시 실행',self.example))
        demo_row.addWidget(button('가상 자세 해제',self.neutral)); v.addWidget(examples)
        calibration,cv=card(); section(cv,'내 손에 맞는 감도 추천','settings'); cv.addWidget(divider())
        self.calibration_info=label('','Muted'); cv.addWidget(self.calibration_info)
        calibration_row=QHBoxLayout(); cv.addLayout(calibration_row)
        calibration_row.addWidget(button('감도 추천 측정 시작',self.start_calibration))
        calibration_row.addWidget(button('측정 취소',lambda:runtime.calibration.cancel() if runtime.calibration else None))
        self.apply_recommendation=button('추천값 저장 및 적용',self.apply_calibration,'Primary','check')
        calibration_row.addWidget(self.apply_recommendation); self.apply_recommendation.setEnabled(False)
        self.calibration_message=label('','Muted'); cv.addWidget(self.calibration_message); v.addWidget(calibration)
        v.addStretch(); self.layout_box=v

    def start_calibration(self):
        if self.runtime.calibration:
            self.runtime.calibration.start();self.applied=False;self.calibration_message.setText('카메라 앞에서 검지만 펴고 5초 동안 정지하세요. 이후 매번 손을 펼친 뒤 좌우 각각 10회 쓸어주세요.')

    def apply_calibration(self):
        c=self.runtime.calibration
        if not c or c.phase!='READY' or c.recommendation is None:return
        patch={'gestures':{'swipe_distance':c.recommendation}}
        def apply():
            try:
                from hand_v2.domain.configuration import merge_leaves,validate_config
                value=self.runtime.config_store.save(patch) if self.runtime.config_store else validate_config(merge_leaves(self.runtime.settings,patch))
                self.runtime.apply_settings(value);self.applied=True
                self.calibration_message.setText('추천값을 적용했습니다. 손을 펼쳐 다시 준비하세요.')
            except (ValueError,OSError) as exc:self.calibration_message.setText('추천값을 적용하지 않았습니다: '+str(exc))
        self.after_release(apply)

    def example(self):
        p=self.runtime.practice_runtime
        if not p:return
        self.demo=True;p.controller.camera_connected(p.controller.state.camera_epoch)
        now=p.clock.now_ms();g=Gesture(self.gestures.currentData());s=p.controller.state
        hands=('demo-left','demo-right') if g in (Gesture.ZOOM_IN,Gesture.ZOOM_OUT,Gesture.FRAME,Gesture.CLAP) else ('demo-hand',)
        p.controller.handle(GestureEvent(p.ids.next_id('demo'),g,hands,now,now,s.context_version,s.camera_epoch))
        p.controller.flush_executor();self.refresh()

    def neutral(self):
        p=self.runtime.practice_runtime
        if p:self.demo=True;p.controller.neutral(True)

    def refresh(self):
        p=self.runtime.practice_runtime
        if not p:self.status.setText('입력 해제 확인 후 연습을 시작합니다. 실제 키 입력·저장 없음.');return
        s=p.controller.state;r=p.vision.last_recognition
        self.status.setText(('가상 예시 포함 · ' if self.demo else '실제 카메라 연습 · ')+
                            '실제 키 입력·파일 저장 없음 · '+('카메라 연결됨' if self.runtime.controller.state.camera_status=='CONNECTED' else '카메라를 켜주세요'))
        self.feedback.setText(f'{s.activation.value} · {s.last_candidate}\n'+('가상 결과: '+s.last_execution.reason if s.last_execution else '명령 대기'))
        progress=self.runtime.practice_progress
        self.tasks.setText('\n'.join(('✓ ' if gesture in progress.completed else '○ ')+name for name,gesture in PracticeProgress.TASKS))
        c=self.runtime.calibration
        if c:
            phases={'IDLE':'측정 전','STILL':'검지를 편 채 5초 정지','LEFT':'손 펼침 → 검지 왼쪽 쓸기','RIGHT':'손 펼침 → 검지 오른쪽 쓸기','READY':'추천 준비 완료','ERROR':'추천 보류'}
            self.calibration_info.setText(f"감도 추천 · {phases.get(c.phase,c.phase)}\n정지 {min(c.still_ms,5000)/1000:.1f}/5초 · 왼쪽 {len(c.left)}/10 · 오른쪽 {len(c.right)}/10\n현재 {self.runtime.settings['gestures']['swipe_distance']:.2f}"+
                (f' → 추천 {c.recommendation:.2f} (자동 적용하지 않음)' if c.recommendation is not None else '')+('\n'+c.error if c.error else ''))
            self.apply_recommendation.setEnabled(c.phase=='READY' and not self.applied)
