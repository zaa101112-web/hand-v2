"""Explicit local probe: authored landmarks -> real Windows snipping request.

Does not measure human recognition, select an area, or save a screenshot.
"""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]

from hand_v2.adapters.windows.snipping import WindowsSnippingTool
from tests.unit.test_vision_control import rig, feed


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-real-launch',action='store_true')
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--linger-seconds',type=int,default=0,choices=range(31))
    args=parser.parse_args()
    if not args.allow_real_launch:parser.error('explicit --allow-real-launch required')
    r,v=rig()
    r.workspace.snipping_tool=WindowsSnippingTool()
    try:
        feed(r,v,'V',1000,1600)
        feed(r,v,'OPEN',1650,1850)
        feed(r,v,'L',1900,3500)
        result=r.controller.state.last_execution
        report={'authored_landmarks':True,'human_hand_test':'NOT_RUN',
                'result_status':result.status.value,'result_reason':result.reason,
                'confirmation_pending':r.controller.state.confirmation_pending,
                'keyboard_chords':r.keyboard.sent_chords,
                'snip_events':sum(e.gesture.value=='G17' for e in v.recognized_events),
                'overlay_visual_check':'PENDING','screenshot_saved':'NOT_REQUESTED'}
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False))
        assert result.reason=='SNIPPING_TOOL_REQUESTED' and report['snip_events']==1
        assert report['confirmation_pending'] and not report['keyboard_chords']
        time.sleep(args.linger_seconds)
    finally:r.close()


if __name__=='__main__':main()
