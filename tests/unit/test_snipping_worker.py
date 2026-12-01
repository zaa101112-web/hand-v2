from threading import Event
import pytest

from hand_v2.adapters.windows.snipping import AsyncSnippingTool
from hand_v2.domain.models import Activation,Gesture
from tests.unit.test_snipping_swipe import ready_snip
from tests.unit.test_one_hand_snip import execute


class Backend:
    def __init__(self,error=False):self.entered=Event();self.finish=Event();self.error=error;self.invoked=0
    def open_overlay(self):pass
    def capture_fullscreen(self,command,cancelled):
        self.entered.set()
        assert self.finish.wait(2)
        if cancelled():raise OSError('cancelled')
        if self.error:raise ValueError('injected worker exception')
        self.invoked+=1


def test_async_capture_is_not_reported_successful_before_result_and_continue_waits():
    r=ready_snip();backend=Backend();port=AsyncSnippingTool(backend,r.clock,prepare=lambda:None);r.workspace.snipping_tool=port
    try:
        execute(r,Gesture.TAB_LEFT,'async')
        assert backend.entered.wait(1)
        assert r.controller.state.snipping_stage=='REQUESTED'
        r.controller.ack_confirmation()
        assert r.controller.state.confirmation_pending
        backend.finish.set();port.job.thread.join(1);r.pump()
        assert r.controller.state.snipping_stage=='DONE' and backend.invoked==1
    finally:backend.finish.set();port.job.thread.join(1);r.close()


def test_stop_cancels_pending_external_capture_and_late_reply_cannot_reactivate():
    r=ready_snip();backend=Backend();port=AsyncSnippingTool(backend,r.clock,prepare=lambda:None);r.workspace.snipping_tool=port
    try:
        execute(r,Gesture.TAB_RIGHT,'async')
        assert backend.entered.wait(1)
        r.controller.stop('F8');backend.finish.set();port.job.thread.join(1);r.pump()
        assert backend.invoked==0
        assert r.controller.state.activation==Activation.WAITING
        assert r.controller.state.snipping_stage==''
    finally:backend.finish.set();port.job.thread.join(1);r.close()


def test_unexpected_worker_exception_does_not_leave_capture_pending_forever():
    r=ready_snip();backend=Backend(error=True);port=AsyncSnippingTool(backend,r.clock,prepare=lambda:None);r.workspace.snipping_tool=port
    try:
        execute(r,Gesture.TAB_LEFT,'async')
        assert backend.entered.wait(1)
        backend.finish.set();port.job.thread.join(1);r.pump()
        assert r.controller.state.snipping_stage=='REARM'
        assert r.controller.state.last_execution.reason=='SNIPPING_CAPTURE_FAILED'
        assert not r.controller.state.blocked_reasons
    finally:backend.finish.set();port.job.thread.join(1);r.close()
