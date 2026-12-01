from hand_v2.domain.models import Activation,GestureEvent,Mode


class VisionControl:
    """Main-thread use case: validate freshness, recognize, then ask the normal policy."""
    def __init__(self,controller,recognizer):
        self.controller=controller;self.recognizer=recognizer
        self.context=None;self.epoch=None;self.last_frame=-1;self.last_at=-1
        self.last_recognition=None
        self.recognized_events=[]
        self.target=None
        self.diagnostic_key=None;self.diagnostic_at=None
        self.snipping_stage=''

    def accept(self,frame):
        self.controller.expire_burst()
        core=self.controller;state=core.state;now=core.clock.now_ms()
        if frame.camera_epoch!=state.camera_epoch or not 0<=now-frame.captured_at_ms<=250:
            return False
        if self.epoch!=frame.camera_epoch:
            self.epoch=frame.camera_epoch;self.last_frame=-1;self.last_at=-1;self.recognizer.reset()
        if frame.frame_id<=self.last_frame or frame.captured_at_ms<=self.last_at:return False
        self.last_frame=frame.frame_id;self.last_at=frame.captured_at_ms
        if self.context!=state.context_version:
            self.recognizer.reset();self.context=state.context_version
        if state.mode==Mode.BROWSER:
            target=core.refresh_target().identity
            if target!=self.target:
                self.recognizer.reset();self.target=target
            state=core.state
        if self.snipping_stage!=state.snipping_stage:
            self.recognizer.reset();self.snipping_stage=state.snipping_stage
        # UI capture may start while WAITING; numeric-three must still cancel it.
        result=self.recognizer.process(frame,state.activation==Activation.ACTIVE or state.mode==Mode.CAPTURE,
                                       ready=state.ready or state.snipping_stage=='READY',continuous=state.burst_remaining>0)
        self.last_recognition=result
        diagnostic=(result.reason or 'POSE', 'WAITING' if state.activation!=Activation.ACTIVE
                    else 'READY' if state.ready else 'REARM')
        if diagnostic!=self.diagnostic_key and (self.diagnostic_at is None or now-self.diagnostic_at>=250):
            core.events.record('state',reason=diagnostic[0],status=diagnostic[1],
                               frame_id=frame.frame_id,epoch=frame.camera_epoch,at_ms=now)
            self.diagnostic_key=diagnostic;self.diagnostic_at=now
        if not frame.hands:
            core.hands_lost(brief=True);return True
        core.show_candidate(result.candidate,tuple(h.hand_id for h in frame.hands))
        if state.burst_remaining and result.prepared_ms>=180:
            core.prepare_continuous()
        else:
            core.neutral(result.neutral or (state.burst_remaining>0 and result.prepared))
        if result.gesture:
            event=GestureEvent(core.ids.next_id('gesture'),result.gesture,result.hand_ids,
                               frame.captured_at_ms,now,state.context_version,frame.camera_epoch)
            self.recognized_events.append(event)
            self.recognized_events=self.recognized_events[-256:]
            core.handle(event)
        return True
