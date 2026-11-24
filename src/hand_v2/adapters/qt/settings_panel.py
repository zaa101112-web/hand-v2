from PySide6.QtWidgets import QAbstractSpinBox,QGridLayout,QHBoxLayout,QFrame,QWidget,QVBoxLayout,QFormLayout,QCheckBox,QDoubleSpinBox,QSpinBox,QLineEdit,QFileDialog

from .presentation import label, button, card, divider, section, heading, SelectBox

class SettingsPanel(QWidget):
    def __init__(self,runtime,after_release,on_applied):
        super().__init__();self.runtime=runtime;self.after_release=after_release;self.on_applied=on_applied
        self.setAccessibleDescription('카메라, 인식 감도, 캡처 저장 폴더와 로그 수준 설정')
        v=QVBoxLayout(self); v.setContentsMargins(0,0,0,0); v.setSpacing(14)
        heading(v,'환경설정','손의 움직임에 맞게 반응과 감도를 조절하세요.')
        grid=QGridLayout(); grid.setSpacing(16); v.addLayout(grid)
        camera,cv=card(); section(cv,'카메라·미리보기','camera'); cv.addWidget(divider())
        cv.addWidget(label('카메라 번호','FieldLabel'))
        self.camera=SelectBox(); self.camera.setAccessibleName('카메라 번호')
        for i in range(4):self.camera.addItem(f'카메라 {i}',i)
        cv.addWidget(self.camera)
        cv.addWidget(label('기본값은 0입니다. 연결할 카메라가 다르면 번호를 바꿔주세요.','Small'))
        self.preview=QCheckBox('미리보기 표시'); cv.addWidget(self.preview); cv.addStretch(1)
        note=QFrame(); note.setObjectName('SoftPanel'); nv=QVBoxLayout(note); nv.setSpacing(5)
        nv.addWidget(label('V로 시작 · 숫자 3으로 중단','FieldLabel'))
        nv.addWidget(label('시작 600ms · 중단 350ms · 자세 해제 180ms · 입력 시효 250ms는 고정됩니다.','Muted'))
        cv.addWidget(note); grid.addWidget(camera,0,0)
        motion,mv=card(); section(mv,'움직임·인식 감도','settings'); mv.addWidget(divider())
        self.form=QFormLayout(); self.form.setSpacing(12)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        mv.addLayout(self.form)
        self.swipe=self.number('쓸기 거리 · 화면 비율',.10,.25,.01)
        self.smoothing=QSpinBox(); self.smoothing.setRange(30,120); self.smoothing.setSuffix(' ms')
        self.smoothing.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.PlusMinus)
        self.smoothing.setAccessibleName('움직임 평활화'); self.form.addRow('움직임 평활화',self.smoothing)
        self.pinch_enter=self.number('집기 시작 비율',.20,.35,.01)
        self.pinch_exit=self.number('집기 해제 비율',.40,.60,.01)
        self.zoom=self.number('양손 확대 확정 비율',1.10,1.30,.01)
        mv.addWidget(label('연습하기에서 감도를 측정하고 추천값을 확인할 수 있습니다.','Small')); mv.addStretch(1)
        grid.addWidget(motion,0,1); grid.setColumnStretch(0,1); grid.setColumnStretch(1,1)
        storage,sv=card(); section(sv,'캡처 저장','capture')
        row=QHBoxLayout(); row.setSpacing(10)
        self.folder=QLineEdit(); self.folder.setPlaceholderText('기본값: Windows 사진 폴더 / HAND-v2')
        self.folder.setAccessibleName('캡처 저장 폴더'); row.addWidget(self.folder,1)
        row.addWidget(button('폴더 선택',self.choose_folder)); sv.addLayout(row)
        sv.addWidget(label('선택한 폴더에 PNG 이미지로 저장합니다.','Small')); v.addWidget(storage)
        cv.insertWidget(6,divider())
        row=QHBoxLayout(); row.addWidget(label('진단 로그 수준','FieldLabel'))
        self.log=SelectBox(); self.log.setAccessibleName('진단 로그 수준'); self.log.addItems(['DEBUG','INFO','WARNING','ERROR'])
        row.addWidget(self.log); cv.insertLayout(7,row)
        policy=label('카메라를 변경하면 제어 대기로 돌아갑니다. 그 밖의 변경 후에는 손을 펼쳐 다시 준비하세요.','Muted'); v.addWidget(policy)
        bottom=QHBoxLayout(); self.message=label('변경한 뒤 설정 저장 및 적용을 눌러주세요.','Muted'); bottom.addWidget(self.message,1)
        self.save_button=button('설정 저장 및 적용',self.save,'Primary','check'); bottom.addWidget(self.save_button)
        v.addLayout(bottom); v.addStretch(1)
        self.reload()

    def number(self,title,low,high,step):
        widget=QDoubleSpinBox();widget.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.PlusMinus);widget.setDecimals(2);widget.setRange(low,high);widget.setSingleStep(step);widget.setAccessibleName(title);self.form.addRow(title,widget);return widget

    def reload(self):
        s=self.runtime.settings;g=s['gestures']
        self.camera.setCurrentIndex(s['camera']['index']);self.preview.setChecked(s['display']['preview'])
        self.swipe.setValue(g['swipe_distance']);self.smoothing.setValue(g['smoothing_tau_ms'])
        self.pinch_enter.setValue(g['pinch_enter']);self.pinch_exit.setValue(g['pinch_exit']);self.zoom.setValue(g['zoom_step_ratio'])
        self.folder.setText(s['capture']['folder'] or '');self.log.setCurrentText(s['logging']['level'])

    def choose_folder(self):
        def choose():
            path=QFileDialog.getExistingDirectory(self,'캡처 저장 폴더',self.folder.text())
            if path:self.folder.setText(path)
        self.after_release(choose)

    def save(self):
        patch={'camera':{'index':self.camera.currentData()},'display':{'preview':self.preview.isChecked()},
               'gestures':{'swipe_distance':self.swipe.value(),'smoothing_tau_ms':self.smoothing.value(),
                           'pinch_enter':self.pinch_enter.value(),'pinch_exit':self.pinch_exit.value(),'zoom_step_ratio':self.zoom.value()},
               'capture':{'folder':self.folder.text().strip() or None},'logging':{'level':self.log.currentText()}}
        def apply():
            try:
                if self.runtime.config_store:value=self.runtime.config_store.save(patch)
                else:
                    from hand_v2.domain.configuration import merge_leaves,validate_config
                    value=validate_config(merge_leaves(self.runtime.settings,patch))
                self.runtime.apply_settings(value);self.on_applied()
                self.message.setText('설정을 저장하고 적용했습니다.' if self.runtime.config_store else '가상 실행에 설정을 적용했습니다. 파일은 저장하지 않았습니다.')
            except (ValueError,OSError) as exc:self.message.setText('설정을 적용하지 않았습니다. '+str(exc))
        if not self.after_release(apply):self.message.setText('다른 작업이 끝난 뒤 다시 저장하세요.')
