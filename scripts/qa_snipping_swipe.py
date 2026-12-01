"""Opt-in authored landmarks -> Windows snip -> clipboard image metadata.

The disposable full-screen color canvas prevents capturing personal content.
No screenshots are stored by this probe; Windows' own capture settings apply.
"""
import argparse
import ctypes
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-real-capture',action='store_true')
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--wait-for-canvas',action='store_true')
    args=parser.parse_args()
    if not args.allow_real_capture:parser.error('--allow-real-capture required')
    from PySide6.QtCore import QTimer,Qt
    from PySide6.QtGui import QPainter,QColor
    from PySide6.QtWidgets import QApplication,QWidget
    from PIL import ImageGrab
    from hand_v2.bootstrap import build_runtime
    from hand_v2.domain.models import ExecutionMode
    from tests.hand_samples import sample_frame

    app=QApplication([])
    class Canvas(QWidget):
        def paintEvent(self,event):
            painter=QPainter(self);w,h=self.width(),self.height()
            for x,y,color in [(0,0,'#e03b42'),(w//2,0,'#35bd69'),(0,h//2,'#3069d6'),(w//2,h//2,'#e9bb32')]:
                painter.fillRect(x,y,w//2+1,h//2+1,QColor(color))
            painter.setPen(QColor('white'))
            painter.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'HAND · V FULL SCREEN CAPTURE QA')
    canvas=Canvas();canvas.setWindowTitle('HAND fullscreen capture QA');canvas.showFullScreen()
    runtime=build_runtime(ExecutionMode.REAL,initialize=False)
    core=runtime.controller;core.initialize(camera_ready=True);core.begin_camera(1);core.camera_connected(1)
    clipboard_seq=ctypes.windll.user32.GetClipboardSequenceNumber
    before=clipboard_seq();begin=None if args.wait_for_canvas else runtime.clock.now_ms();last=None
    report={'source':'AUTHORED_LANDMARKS_REAL_WINDOWS_CAPTURE','human_accuracy':'NOT_RUN',
            'raw_images_saved':False,'changes':[],'frame_gaps_ms':[]}
    previous=None;finished=False

    def finish():
        nonlocal finished
        if finished:return
        finished=True;timer.stop()
        result=core.state.last_execution
        report.update(last_reason=result.reason if result else None,last_detail=result.detail if result else None,snipping_stage=core.state.snipping_stage,
                      foreground_path=runtime.foreground.snapshot().executable_path,
                      recognized_gestures=[e.gesture.value for e in runtime.vision.recognized_events],
                      clipboard_changed=clipboard_seq()!=before,
                      owned_keys=list(core.state.keyboard_state.owned_keys))
        if report['clipboard_changed']:
            try:
                captured=ImageGrab.grabclipboard()
                if hasattr(captured,'size'):
                    w,h=captured.size
                    samples=[captured.convert('RGB').getpixel((int(w*x),int(h*y))) for x,y in [(.15,.25),(.85,.25),(.15,.75),(.85,.75)]]
                    expected=[(224,59,66),(53,189,105),(48,105,214),(233,187,50)]
                    report['image_size']=[w,h];report['corner_colors']=samples
                    report['canvas_colors_match']=all(max(abs(a-b) for a,b in zip(actual,want))<=3 for actual,want in zip(samples,expected))
                    screen=canvas.screen();scale=screen.devicePixelRatio()
                    report['expected_size']=[round(screen.geometry().width()*scale),round(screen.geometry().height()*scale)]
            except OSError as exc:report['clipboard_error']=type(exc).__name__
        report['success']=(report['last_reason']=='SNIPPING_FULLSCREEN_REQUESTED'
            and report.get('canvas_colors_match',False) and report.get('image_size')==report.get('expected_size')
            and not report['owned_keys'])
        core.stop('QA finished');runtime.close()
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k not in ('frame_gaps_ms','changes')},ensure_ascii=False),flush=True)
        canvas.close();app.quit()

    def tick():
        nonlocal previous,last,begin
        now=runtime.clock.now_ms()
        if begin is None:
            if runtime.foreground.snapshot().hwnd!=int(canvas.winId()):return
            begin=now
        elapsed=now-begin
        runtime.pump();runtime.scheduler.run_due();core.tick()
        if elapsed<600:return
        if previous is not None:report['frame_gaps_ms'].append(now-previous)
        previous=now
        # Generous stationary intervals keep UI launch overhead out of swipe timing.
        if elapsed<1400:pose='V';offset=0
        elif elapsed<2000:pose='OPEN';offset=0
        elif elapsed<3400:pose='L';offset=0
        elif elapsed<6000:pose='OPEN';offset=0
        elif elapsed<6500:pose='V';offset=.24*(elapsed-6000)/500
        elif elapsed<7000:pose='V';offset=.24
        else:pose='OPEN';offset=0
        runtime.vision.accept(sample_frame(now,pose,offset=offset));core.flush_executor()
        current=(core.state.snipping_stage,core.state.last_execution.reason if core.state.last_execution else None)
        if current!=last:
            report['changes'].append({'at':elapsed,'stage':current[0],'reason':current[1],
                                      'target':runtime.foreground.snapshot().executable_path})
            last=current
        if elapsed>=9500:finish()
    timer=QTimer();timer.timeout.connect(tick);timer.start(25)
    QTimer.singleShot(60000 if args.wait_for_canvas else 13000,finish)
    app.exec()
    return 0 if report.get('success') else 1


if __name__=='__main__':
    from multiprocessing import freeze_support
    freeze_support()
    raise SystemExit(main())
