from hand_v2.domain.models import Activation


def control_status(state):
    if state.activation!=Activation.ACTIVE:return '제어 대기 · V로 시작하세요'
    if state.blocked_reasons or state.release_pending:return '제어 보류 · 상태를 확인하세요'
    if state.confirmation_pending:
        if state.confirmation_reason=='SNIPPING_TOOL':
            return {'REARM':'캡처 도구에서 손을 펼쳐 준비하세요',
                    'READY':'V 좌우 쓸기 · 전체 화면 캡처 가능',
                    'REQUESTED':'전체 화면 캡처 요청 중',
                    'DONE':'캡처 요청 완료 · 확인 후 계속을 누르세요'}.get(state.snipping_stage,'캡처를 마치고 계속을 누르세요')
        return '확인 창을 닫고 계속을 누르세요'
    if state.dialog_lock:return '열린 창에서 작업을 마쳐주세요'
    if state.burst_remaining:
        return f'연속 {state.burst_remaining}회 남음 · '+('동작 가능' if state.ready else '잠깐 멈춰 준비')
    if state.ready:return '제어 중 · 동작 가능'
    if state.burst_end_reason:
        reason={'TIMEOUT':'12초간 동작 없음','HANDS_LOST':'손 추적 끊김','FINISHED':'3회 또는 단일 동작 완료',
                'TARGET_CHANGED':'대상 창 변경','INPUT_RESULT':'입력 중단','CONTEXT':'상태 변경'}.get(state.burst_end_reason,'종료')
        return f'연속 종료 ({reason}) · 손을 펼쳐 일반 동작 준비'
    return '제어 중 · 손을 펼쳐 준비하세요'
