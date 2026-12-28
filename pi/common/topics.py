"""버스 토픽 — 한 곳에서만 정해요 (UNS 방식 `cr/…` · 비전은 pi/vision/README.md "메시지"의 `vision/*` 그대로).

모든 페이로드는 JSON 객체이고 `ts`(파이 벽시계 epoch 초)를 가져요. 모양은 보내는 쪽 코드(`collector/service.py` · `vision/publish.py`)와 `docs/메가_라즈베리파이_메시지_형식.md`.
"""

from __future__ import annotations

ROOT = "cr"

# 🎛 메가 (collector가 보냄)
MEGA_HELLO = "cr/mega/hello"  # retained · 켜질 때 hello + reboot 여부
MEGA_HB = "cr/mega/hb"  # retained · 1초마다 상태
MEGA_TEL_PREFIX = "cr/mega/tel"
MEGA_TEL_ALL = "cr/mega/tel/+"  # retained · 묶음별 최신 값 (합친 모양)
MEGA_EVT = "cr/mega/evt"  # 메가 evt 그대로 + ts
MEGA_LINK = "cr/mega/link"  # retained · 연결 상태 · 통계 · 재시작

# 🎛 명령 (dashboard · access → collector → 메가)
CMD_REQ = "cr/cmd/req"
CMD_RES = "cr/cmd/res"

# 🔔 경보 (collector)
ALARM_STATE = "cr/alarm/state"  # retained · 모든 경보의 지금 상태
ALARM_EVENT = "cr/alarm/event"  # 상태가 바뀔 때
ALARM_ACK = "cr/alarm/ack"  # 요청 (dashboard → collector)
ALARM_SHELVE = "cr/alarm/shelve"  # 요청 (dashboard → collector)

# 🪪 출입 (access)
ACCESS_EVENT = "cr/access/event"
ACCESS_STATE = "cr/access/state"  # retained
ACCESS_REQ = "cr/access/req"  # 요청 (dashboard → access): 나가기 버튼 · 카드 안/밖 고침

# ⚙️ 시스템
SYS_CLOCK = "cr/sys/clock"  # retained · 파이 시각 상태 (dashboard)
SYS_AUDIT = "cr/sys/audit"  # 운영 기록 (로그인 · 확인 · 보류 · 시각 맞춤 …) → collector가 DB에
SYS_STATUS_PREFIX = "cr/sys/status"
SYS_STATUS_ALL = "cr/sys/status/+"  # retained · 서비스 상태 (MQTT last will = offline)

# 🧪 개발용 (가짜 RFID 태그)
DEV_TAP = "cr/dev/tap"

# 👁 비전 (pi/vision/README.md "메시지" 그대로)
VISION_PERSONS = "vision/persons"
VISION_EVENTS = "vision/events"
VISION_STATUS = "vision/status"
VISION_FRAME = "vision/frame"  # 외부 카메라 그림 한 장 (비전 → dashboard) · 누가 볼 때만 · 저장하지 않고 WebSocket에도 안 실음
VISION_FRAME_REQ = "vision/frame_req"  # "지금 보는 사람이 있음" (dashboard → 비전)
VISION_ALL = "vision/#"

_RETAINED_EXACT = frozenset({MEGA_HELLO, MEGA_HB, MEGA_LINK, ALARM_STATE, ACCESS_STATE, SYS_CLOCK})
_RETAINED_PREFIX = (MEGA_TEL_PREFIX + "/", SYS_STATUS_PREFIX + "/")


def mega_tel(src: str) -> str:
    return f"{MEGA_TEL_PREFIX}/{src}"


def sys_status(service: str) -> str:
    return f"{SYS_STATUS_PREFIX}/{service}"


def is_retained(topic: str) -> bool:
    """이 토픽은 retained로 보내요 (새 구독자가 마지막 값을 바로 받음)."""
    return topic in _RETAINED_EXACT or topic.startswith(_RETAINED_PREFIX)


def ws_kind(topic: str) -> str | None:
    """WebSocket 메시지 `type` — 화면으로 보내지 않는 토픽은 None."""
    if topic.startswith(MEGA_TEL_PREFIX + "/"):
        return "tel"
    if topic.startswith(SYS_STATUS_PREFIX + "/"):
        return "status"
    return _WS_KIND.get(topic)


_WS_KIND = {
    MEGA_HELLO: "hello",
    MEGA_HB: "hb",
    MEGA_EVT: "evt",
    MEGA_LINK: "link",
    CMD_REQ: "cmd_req",
    CMD_RES: "cmd_res",
    ALARM_STATE: "alarm_state",
    ALARM_EVENT: "alarm_event",
    ACCESS_STATE: "access_state",
    ACCESS_EVENT: "access_event",
    SYS_CLOCK: "clock",
    SYS_AUDIT: "audit",
    VISION_PERSONS: "vision_persons",
    VISION_EVENTS: "vision_event",
    VISION_STATUS: "vision_status",
}
