"""Open the installed Windows Snipping Tool; never synthesize input.

The desktop URI entry point needs neither package identity nor a callback
registration. A successful request is not proof that a screenshot was saved.
"""
import os


class WindowsSnippingTool:
    def __init__(self, startfile=None, foreground=None, clock=None, capture=None):
        self._startfile=startfile if startfile is not None else os.startfile
        self.foreground,self.clock=foreground,clock
        self.capture=capture

    def open_overlay(self):
        # Open the editor, not a remembered fullscreen selection: opening L
        # must never take a screenshot before the subsequent V confirmation.
        self._startfile('ms-screensketch:')

    def capture_fullscreen(self, command, cancelled=lambda:False):
        # Recheck immediately before requesting a screenshot. Never bring the
        # tool to the foreground or send a fallback key into another app.
        if self.foreground is None or self.clock is None:raise OSError('capture boundary unavailable')
        current=self.foreground.snapshot()
        if (command.target!='SNIPPING_TOOL' or command.action.value!='SNIP_FULLSCREEN'
                or not current.is_snipping_tool or command.target_snapshot is None
                or current.identity!=command.target_snapshot.identity
                or self.clock.now_ms()>command.deadline_ms):
            raise OSError('capture target changed or request expired')
        from .snipping_uia import capture_fullscreen
        deadline=self.clock.now_ms()+2500
        identity=current.identity
        def allowed():
            target=self.foreground.snapshot()
            # Opening the mode picker creates a same-process popup HWND.
            return (not cancelled() and self.clock.now_ms()<=deadline and target.is_snipping_tool
                    and target.identity[1:]==identity[1:])
        (self.capture or capture_fullscreen)(command,allowed)


class AsyncSnippingTool:
    """A cancellable UIA worker keeps camera/STOP/UI processing on the main thread."""
    def __init__(self, backend, clock, prepare=None):
        # Import COM on the main thread so the worker explicitly owns its MTA.
        if prepare is None:
            from comtypes.client import GetModule
            GetModule('UIAutomationCore.dll')
        else:prepare()
        from hand_v2.adapters.jobs import LatestJob
        from threading import Event
        self.backend,self.clock=backend,clock
        self.cancelled=Event();self.job=LatestJob(self._execute);self.pending=None

    def open_overlay(self):self.backend.open_overlay()

    def submit_fullscreen(self, command):
        if self.pending:raise OSError('capture already in progress')
        self.cancelled.clear();self.pending=command;self.job.submit(command)
        return None

    def _execute(self, command):
        from hand_v2.domain.models import Result,Status
        try:
            self.backend.capture_fullscreen(command,self.cancelled.is_set)
            status,reason=Status.SENT,'SNIPPING_FULLSCREEN_REQUESTED'
        except OSError as exc:
            status,reason=(Status.CANCELLED,'SNIPPING_CAPTURE_CANCELLED') if self.cancelled.is_set() else (Status.FAILED,'SNIPPING_CAPTURE_FAILED')
            return Result(command.command_id,command.context_version,self.clock.now_ms(),status,reason,str(exc.__cause__ or exc)[:400])
        return Result(command.command_id,command.context_version,self.clock.now_ms(),status,reason)

    def drain(self):
        results=[]
        for result,error in self.job.poll():
            command=self.pending;self.pending=None
            if error and command:
                from hand_v2.domain.models import Result,Status
                result=Result(command.command_id,command.context_version,self.clock.now_ms(),Status.FAILED,'SNIPPING_CAPTURE_FAILED',error)
            if result is not None:results.append(result)
        return results

    def cancel_pending(self):self.cancelled.set()

    def close(self):
        self.cancel_pending()
        return self.job.close()
