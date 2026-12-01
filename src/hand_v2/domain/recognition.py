from dataclasses import dataclass
from .features import describe_hand,FingerState
from .models import Gesture
from .motion import MotionRecognizer
from .sequences import PairRecognizer,FistOpenRecognizer
from .clap import FistBumpRecognizer
from .continuous import LongFistRecognizer


@dataclass(frozen=True,slots=True)
class Recognition:
    gesture: Gesture | None = None
    hand_ids: tuple[str,...] = ()
    neutral: bool = False
    candidate: str = '손동작 대기'
    progress: float = 0.0
    reason: str = ''
    prepared: bool = False
    # A measured motion pause, unlike a newly observed OPEN/OK pose.
    prepared_ms: int = 0


class GestureRecognizer:
    def __init__(self,settings=None):
        self.settings=settings or {}
        self.epoch=None;self.last_at=None
        self.reset()

    def reset(self):
        self._hold_key=None;self._hold_since=None;self._hold_fired=False
        s=self.settings
        self.motion=MotionRecognizer(s.get('swipe_distance',.15),s.get('smoothing_tau_ms',60))
        self.pair=PairRecognizer(s.get('pinch_enter',.30),s.get('pinch_exit',.45),s.get('zoom_step_ratio',1.15),s.get('smoothing_tau_ms',60))
        self.fist=FistOpenRecognizer()
        self.clap=FistBumpRecognizer()
        self.burst_start=LongFistRecognizer()
        self._continuous=False

    def _hold(self,key,at,ms,gesture,label):
        if key!=self._hold_key:
            self._hold_key=key;self._hold_since=at;self._hold_fired=False
        progress=min(1,(at-self._hold_since)/ms)
        event=None
        if progress>=1 and not self._hold_fired:
            event=gesture;self._hold_fired=True
        return Recognition(event,(key[1],),False,label,progress)

    def process(self,frame,active,ready=True,continuous=False):
        at=frame.captured_at_ms
        if frame.camera_epoch!=self.epoch:
            self.reset();self.last_at=None;self.epoch=frame.camera_epoch
        if self.last_at is not None and at<=self.last_at:
            return Recognition(reason='STALE_FRAME')
        if self.last_at is not None and at-self.last_at>100:self.reset()
        self.last_at=at
        if continuous!=self._continuous:
            self.motion.reset();self.pair.reset();self.fist.reset();self.clap.reset()
            self._continuous=continuous
        features=tuple(describe_hand(h,frame.image_width,frame.image_height) for h in frame.hands)
        if not features:
            self.reset();return Recognition(candidate='손 없음',reason='NO_HAND')
        stop=next((f for f in features if f.pose=='THREE'),None)
        if stop:
            self.burst_start.reset()
            self.motion.reset();self.pair.reset();self.fist.reset();self.clap.reset()
            if not active:
                self._hold_key=None;self._hold_since=None;self._hold_fired=False
                return Recognition(hand_ids=(stop.hand_id,),candidate='제어 대기 · V로 시작하세요')
            return self._hold(('THREE',stop.hand_id),at,350,Gesture.STOP,'숫자 3 · 중단 준비')
        entered,entry_progress=self.burst_start.update(features,at,enabled=not continuous)
        if self.burst_start.claimed:
            self.motion.reset();self.pair.reset();self.fist.reset();self.clap.reset()
            self._hold_key=None;self._hold_since=None;self._hold_fired=False
            return Recognition(Gesture.BURST_START if entered else None,(features[0].hand_id,),False,
                '3회 연속 시작 · 검지/V 또는 양손 OK로 잠깐 멈춰 준비하세요',entry_progress,'BURST_START')
        if len(features)==1 and features[0].pose=='V' and not active:
            return self._hold(('V',features[0].hand_id),at,600,Gesture.START,'V · 시작 준비')
        if active and len(features)==1 and features[0].pose=='THUMB':
            self.motion.reset();self.pair.reset();self.fist.reset();self.clap.reset()
            return self._hold(('THUMB',features[0].hand_id),at,600,Gesture.THUMB,'엄지 · 북마크 준비')
        if active and ready and len(features)==1 and features[0].pose=='L':
            self.motion.reset();self.pair.reset();self.fist.reset();self.clap.reset()
            return self._hold(('L',features[0].hand_id),at,800,Gesture.SNIP,'한 손 L · Windows 캡처 준비 (0.8초)')
        self._hold_key=None;self._hold_since=None;self._hold_fired=False
        if active and len(features)==2:
            self.motion.reset();self.fist.reset()
            gesture,progress,reason=self.pair.update(features,frame.hands,frame.image_width,frame.image_height,at,continuous,ready)
            clap,clap_progress,clap_reason=self.clap.update(frame.hands,frame.image_width,frame.image_height,at,ready)
            if clap_reason:
                labels={'CLAP_HOLD':'두 주먹 감지 · 잠깐 멈춰 준비하세요',
                        'CLAP_APART':'준비 완료 · 두 주먹을 가볍게 모으세요',
                        'CLAP_CLOSING':'두 주먹 간격을 줄이세요 · 서로 부딪칠 필요 없어요',
                        'CLAP_REOPEN':'가까워짐 확인 · 두 주먹을 다시 벌리세요',
                        'CLAP_CONFIRMED':'두 주먹 맞대기 확정 · 현재 탭 닫기',
                        'CLAP_NOT_READY':'손을 펼쳐 동작 가능 상태를 기다리세요',
                        'CLAP_TOO_CLOSE':'두 주먹을 조금 더 벌려 준비하세요',
                        'CLAP_POSE_BRIEF':'주먹을 유지하세요 · 손가락 인식 확인 중',
                        'CLAP_POSE_LOST':'주먹 모양이 풀렸어요 · 다시 쥐고 잠깐 멈추세요',
                        'CLAP_HAND_SIZE':'두 주먹 전체를 화면에 보여주세요',
                        'CLAP_TRACK_CHANGED':'손 추적이 바뀌었어요 · 손을 펼쳐 다시 준비하세요',
                        'CLAP_HEIGHT':'두 주먹을 비슷한 높이로 맞춰주세요',
                        'CLAP_DEPTH':'두 주먹을 카메라에서 비슷한 거리에 두세요',
                        'CLAP_REVERSED':'두 주먹을 안쪽으로 함께 모으세요',
                        'CLAP_NOT_NEAR':'조금 더 가까이 모은 뒤 벌려주세요',
                        'CLAP_CLOSE_TIMEOUT':'천천히 멈추지 말고 한 번에 모아주세요',
                        'CLAP_REOPEN_TIMEOUT':'모은 뒤 주먹을 유지하며 다시 벌려주세요',
                        'CLAP_TOO_FAST':'조금 더 천천히 모았다가 벌려주세요'}
                return Recognition(clap,tuple(f.hand_id for f in features),False,labels[clap_reason],clap_progress,clap_reason)
            labels={'L_FRAME':'양손 L · 캡처 준비','PINCH_BASELINE':'양손 OK · 잠깐 멈춰 기준 잡기',
                    'PINCH_ZOOM':'양손 OK 인식됨 · 벌리면 확대 / 모으면 축소',
                    'PINCH_RELEASE':'양손 엄지·검지를 붙여 OK 모양을 만드세요',
                    'PINCH_SHAPE':'줌은 양손 OK · 탭 닫기는 두 주먹 맞대기',
                    'PINCH_ADJUST':'집기를 유지하세요 · 엄지와 검지를 붙이세요',
                    'HANDS_TOO_CLOSE':'양손을 조금 벌린 뒤 OK 모양을 만드세요',
                    'CONFIRMED':'양손 확대·축소 확정','RELEASE_REQUIRED':'손을 펼쳐 다음 동작을 준비하세요'}
            prepared=continuous and reason in ('PINCH_BASELINE','PINCH_ZOOM','CONFIRMED')
            return Recognition(gesture,tuple(f.hand_id for f in features),all(f.pose=='OPEN' for f in features),labels.get(reason,'두 손 인식 중'),progress,reason,prepared)
        self.pair.reset();self.clap.reset()
        if active and len(features)==1:
            gesture=self.fist.update(features[0],at,ready)
            if gesture:
                self.motion.reset();return Recognition(gesture,(features[0].hand_id,),False,'주먹 → 펼침 확정',1)
            if features[0].pose in ('INDEX','V'):
                gesture,progress,reason=self.motion.update(features[0],at,frame.image_width,frame.image_height,continuous,ready)
                label='검지를 좌우로 쓸거나 원을 그리세요' if features[0].pose=='INDEX' else 'V를 좌우 또는 위아래로 쓸어주세요'
                if reason=='MOTION_READY':label='검지 인식됨 · 좌우로 움직이세요' if features[0].pose=='INDEX' else 'V 인식됨 · 움직일 준비'
                if reason=='MOTION_TOO_SLOW':label='손을 펼친 뒤 조금 더 빠르게 쓸어주세요'
                if reason=='RELEASE_REQUIRED':label='자세를 풀고 다시 동작하세요'
                if continuous and reason in ('RELEASE_REQUIRED','PAUSE_REQUIRED'):label='동작 끝에서 잠깐 멈춰 다음 동작을 준비하세요'
                prepared=continuous and reason=='MOTION_READY'
                return Recognition(gesture,(features[0].hand_id,),False,label,progress,reason,prepared,
                                   180 if prepared and not ready else 0)
        else:self.fist.reset()
        self.motion.reset()
        ids=tuple(f.hand_id for f in features)
        # Rearm only with the explicit open-palm release shown in the UI.
        # A fist is part of G13 and often a return movement after a swipe;
        # treating it as neutral can restore tabs or arm an unintended reverse.
        neutral=all(f.pose=='OPEN' for f in features)
        names={'V':'V 자세','OPEN':'펼친 손 · 자세 해제','FIST':'주먹 · 준비하려면 손을 펼치세요','UNKNOWN':'손가락을 분명히 보여주세요','THUMB':'엄지 자세','L':'L 자세'}
        label=names.get(features[0].pose,'손동작 준비') if len(features)==1 else '두 손 인식 중'
        if len(features)==1 and features[0].pose=='FIST' and not continuous:
            label=f'한 손 주먹 유지 · 3회 연속 시작 {int(entry_progress*100)}% (1.5초)'
        if len(features)==1 and features[0].pose=='UNKNOWN':
            f=features[0]
            if f.palm_size<20:label='손 전체를 카메라에 조금 더 가까이 보여주세요'
            elif f.fingers[1]==FingerState.UNKNOWN:label='검지를 끝까지 펴고 손바닥을 카메라 쪽으로 보여주세요'
            elif f.fingers[0]==FingerState.UNKNOWN:label='엄지를 손바닥 쪽으로 조금 접어주세요'
            else:
                unclear=[name for name,state in zip(('중지','약지','새끼손가락'),f.fingers[2:]) if state==FingerState.UNKNOWN]
                label='·'.join(unclear)+': 조금 더 접어주세요' if unclear else '나머지 손가락을 접어 자세를 분명히 해주세요'
        return Recognition(hand_ids=ids,neutral=neutral,candidate=label,reason='UNKNOWN_POSE' if any(f.pose=='UNKNOWN' for f in features) else '')
