"""Opt-in synthetic landmarks -> product recognizer -> real Chrome QA.

Uses only disposable local A/B tabs. Inspect URL and click Start on B.
No command endpoint, no forced focus, no camera or human-accuracy claims.
"""
import argparse
from dataclasses import asdict,replace
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
from threading import Thread
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]


def can_wait_for_closed_tab(same_window,clap_seen,tab_unloaded,elapsed_ms):
    """Observation-only pause: never feed input while the next page is unknown."""
    return same_window and clap_seen and tab_unloaded and 0<=elapsed_ms<=1000


def frames(interval=25,relative_contact=False):
    from tests.hand_samples import sample_frame
    from tests.unit.test_fist_image_distance import projected_bump
    from tests.unit.test_extended_recognition import zoom_frame
    for t in range(0,1250,interval):yield sample_frame(1000+t,'V' if t<=600 else 'OPEN')
    for start,sep in ((1250,.70),(3350,.38)):
        for t in range(0,1050,interval):yield zoom_frame(1000+start+t,.50 if t<250 else sep)
        end=3350 if start==1250 else 5550
        for t in range(start+1050,end,interval):yield sample_frame(1000+t,'OPEN')
    # Preserve model joint angles while tilting the fists toward the camera.
    # Spacing follows projected palm size, not inferred palm depth.
    if relative_contact:
        from tests.unit.test_fist_relative_contact import near_bump
        closing=near_bump(interval=interval,left_share=1)
    else:closing=projected_bump(interval=interval)
    for f in closing:
        last=f.captured_at_ms+5550
        yield replace(f,frame_id=last,captured_at_ms=last)
    for at in range(last+interval,10050,interval):yield sample_frame(at,'OPEN')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--ack-real-input',action='store_true',required=True)
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--label',default='m10-chrome')
    parser.add_argument('--relative-contact',action='store_true',help='One anchored fist, near gap 1.55L, then reopen')
    args=parser.parse_args()
    if not args.label.replace('-','').isalnum():parser.error('invalid label')
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from hand_v2.bootstrap import build_runtime
    app=QApplication([]);app.setQuitOnLastWindowClosed(False)
    r=build_runtime('WINDOWS_REAL');r.controller.recover('CAMERA_UNAVAILABLE')
    token=secrets.token_hex(16);pages={};unloaded=set();armed=False;started=None;hwnd=None;cursor=0
    trace=[];checks=[];executions={};status='WAITING';baseline=None;last_at=None;max_gap=0;transition_since=None
    plan=list(frames(relative_contact=args.relative_contact))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            name=self.path[1:]
            if name not in ('A','B'):return self.send_error(404)
            html='''<!doctype html><meta charset="utf-8"><title>HAND two hand QA NAME</title>
<style>body{font:24px system-ui;background:#f4f7fa;color:#17342f;margin:40px}button{font:24px system-ui;padding:20px}#metrics{margin-top:40px}</style>
<h1>HAND 양손 OK·두 주먹 QA · NAME</h1><p>별도 시험 탭. 합성 관절 → 제품 인식기 → 실제 Chrome.</p>
<p>자동 순서: 확대 → 축소 → 두 주먹 맞대기로 B 탭 닫기. A 탭은 남습니다.</p>
<button id="start">검증 시작 (B 탭)</button><pre id="metrics"></pre>
<script>const token='TOKEN',name='NAME';
function data(){return {token,name,ratio:devicePixelRatio,focused:document.hasFocus(),visible:document.visibilityState==='visible'};}
function report(arm=false){const d={...data(),arm};document.querySelector('#metrics').textContent=JSON.stringify({tab:name,ratio:d.ratio},null,2);fetch('/report',{method:'POST',body:JSON.stringify(d)}).catch(()=>{});}
document.querySelector('#start').onclick=()=>{report(true);document.querySelector('#start').hidden=true;};
setInterval(()=>report(),100);addEventListener('focus',()=>report());
addEventListener('pagehide',()=>navigator.sendBeacon('/report',JSON.stringify({...data(),unloaded:true})));report();</script>'''.replace('TOKEN',token).replace('NAME',name)
            body=html.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_POST(self):
            nonlocal armed
            try:
                size=int(self.headers.get('Content-Length','0'))
                if self.path!='/report' or not 0<size<=2048:return self.send_error(400)
                data=json.loads(self.rfile.read(size))
                if data.get('token')!=token or data.get('name') not in ('A','B'):return self.send_error(403)
                name=data['name'];pages[name]={k:v for k,v in data.items() if k!='token'}
                pages[name]['received']=time.monotonic()
                if data.get('unloaded'):unloaded.add(name)
                if data.get('arm') and name=='B':armed=True
                self.send_response(204);self.end_headers()
            except (ValueError,UnicodeDecodeError):self.send_error(400)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);server.daemon_threads=True
    Thread(target=server.serve_forever,daemon=True).start()
    (ROOT/f'.build-staging/{args.label}-session.json').write_text(json.dumps({'url':f'http://127.0.0.1:{server.server_port}','pid':__import__('os').getpid()}),encoding='utf-8')
    print('Waiting for explicit Start on local B page',flush=True)

    def finish(value,reason=None):
        nonlocal status
        status=value;timer.stop();r.controller.stop('Two hand QA finished');closed=r.close()
        if not closed:status='FAIL';reason='Key release unconfirmed'
        report=dict(status=status,error=reason,checks=checks,trace=trace,executions=list(executions.values()),
            source='AUTHORED_LANDMARKS_PRODUCT_RECOGNIZER_REAL_CHROME',human_accuracy='NOT_RUN',camera_tested=False,nominal_synthetic_interval_ms=25,
            close_scenario='ANCHORED_FIST_RELATIVE_NEAR' if args.relative_contact else 'PROJECTED_FIST_BUMP',
            shutdown_ok=closed,max_frame_gap_ms=max_gap,foreground_hwnd=hwnd,unloaded=sorted(unloaded),
            owned_keys=list(r.controller.state.keyboard_state.owned_keys))
        (ROOT/f'docs/validation/{args.label}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(dict(status=status,error=reason,checks=len(checks))),flush=True);app.quit()

    def pump():
        nonlocal started,hwnd,cursor,baseline,status,last_at,max_gap,transition_since
        r.scheduler.run_due();r.pump();fg=r.controller.refresh_target()
        result=r.controller.state.last_execution
        if result:executions[result.command_id]=asdict(result)
        fresh=[p for p in list(pages.values()) if p['focused'] and p['visible'] and not p.get('unloaded') and time.monotonic()-p['received']<.45]
        page=max(fresh,key=lambda x:x['received']) if fresh else None
        if started is None:
            if not armed or page is None or page['name']!='B' or not fg.is_chrome or r.controller.state.release_pending:return
            if 'A' not in pages:return
            started=r.clock.now_ms();hwnd=fg.hwnd;baseline=page.copy();status='RUNNING'
        elif not page or not fg.is_chrome or fg.hwnd!=hwnd:
            now=r.clock.now_ms()
            if transition_since is None:transition_since=now
            if can_wait_for_closed_tab(fg.is_chrome and fg.hwnd==hwnd,
                                       bool(trace and trace[-1]['gesture']=='G15'),'B' in unloaded,now-transition_since):
                return  # No landmark frames or commands while page focus is unknown.
            return finish('FAIL','QA page lost focus or heartbeat')
        if transition_since is not None:
            started+=r.clock.now_ms()-transition_since
            transition_since=None
        if cursor>=len(plan):return finish('PASS' if len(checks)==3 else 'FAIL','Missing checks' if len(checks)!=3 else None)
        template=plan[cursor];now=r.clock.now_ms();offset=template.captured_at_ms-1000
        if now-started<offset:return
        if now-started-offset>100:return finish('FAIL','Frame scheduling exceeded 100ms')
        cursor+=1
        if last_at is not None:
            max_gap=max(max_gap,now-last_at)
            if now-last_at>100 and offset<6700:
                return finish('FAIL','QA frame delivery gap exceeded production 100ms tracking limit')
        last_at=now
        frame=replace(template,frame_id=now,captured_at_ms=now,camera_epoch=r.controller.state.camera_epoch)
        r.vision.accept(frame);r.controller.flush_executor()
        result=r.vision.last_recognition
        if result.gesture:trace.append(dict(at_ms=now-started,gesture=result.gesture.value))
        i=len(checks)
        if i<3 and offset>=(2800,4900,8000)[i]:
            effect=(page['name']=='B' and page['ratio']>baseline['ratio'] if i==0 else
                    page['name']=='B' and page['ratio']==baseline['ratio'] if i==1 else
                    page['name']=='A' and 'B' in unloaded)
            sent=[x for x in executions.values() if x['status']=='SENT']
            ok=effect and len(sent)==i+1 and len(executions)==i+1
            checks.append(dict(task=('zoom_in','zoom_out','clap_close')[i],sent=len(sent),page=page.copy(),passed=ok))
            if not ok:return finish('FAIL','Page effect or command count mismatch')

    def guarded():
        try:pump()
        except Exception as exc:finish('FAIL',repr(exc))
    timer=QTimer();timer.timeout.connect(guarded);timer.start(10)
    QTimer.singleShot(600000,lambda:finish('FAIL','Overall timeout'))
    app.exec();server.shutdown();server.server_close()
    return 0 if status=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
