# 🏭 관제 구조 — 현업 방식을 우리 규모로

> 🎯 반도체 · 제약 클린룸의 설비 관제(FMCS · SCADA · HMI) 방식을 조사해, 우리 관제 프로그램에 무엇을 어떻게 가져올지 정리 · 👤 박지원 · 🌿 `part/integration` · 상태 💡 **아이디어 안 (2026-12-17)**

> 📚 조사 범위: 표준(ISA-95 · ISA-101 · ISA-18.2 · IEC 61511 · IEC 60204-1 · IEC 62443 · ISO 14644-2) · 규제(EU GMP Annex 1 · 11 · 15 · FDA · MHRA) · 업체 기술 문서 — 출처 89개 중 74개는 본문 확인, 15개는 검색 요약만 (원문 확인 필요)
> ⚠️ 표준 원문은 유료라 공식 소개 · 공개 발췌 · 규제 문서 · 업체 문서로 대신했어요. 이 문서의 **"제안" 숫자는 업계 숫자가 아니라 우리 첫 값**이에요 (시험 뒤 고침).

## 0. 한눈에 — 이미 맞는 것 · 새로 가져올 것

| 현업 방식 | 우리 지금 | 가져올 것 (💡) |
|---|---|---|
| 제어 · 안전은 PLC, 감시 · 기록은 SCADA | ✅ 메가 = PLC · 파이 = SCADA ([`control-system.md`](control-system.md) 1장) | 책임표 · 고장 때 동작표 (2장) |
| PLC ↔ SCADA 생존 신호 (주기의 3~5배 안에 끊김 판단) | ✅ `ping` · `hb` 1초 · 3초 끊김 | 메가 줄에 순번(`seq`) · 끊긴 구간을 화면 · 기록에 표시 |
| 고성능 HMI (ISA-101): 회색 바탕 · 색은 이상일 때만 · 화면 4단계 | 화면 9개 목록만 | 화면 규칙 · 4단계 화면 구성 (3장) |
| 경보 관리 (ISA-18.2): 상태 · 우선순위 · 정리표 · 지연 · 셸빙 · KPI | 경보 검사만 계획 | 경보 원칙 · 정리표 · 문 열림 억제 · KPI (4장) |
| 기록 · 데이터 무결성 (ALCOA+ · 감사 추적) | SQLite 1초 기록 | 원천/서버 시각 분리 · 시각 품질 · 사유 필수 · 원래 시각 보존 (5장) |
| 에어샤워: 두 문 인터록 · 문 사이 지연 · 표시등 · 비상 시 해제 | ✅ 두 문 동시 열림 금지 · 나갈 때 분사 없음 | 문 사이 지연 · 퍼지 · 표시 규칙 (6장) |
| 태그 사전 하나 · 계기 이름 (ISA-5.1) · 토픽 트리 | 채널 목록 (임시 이름) | 표시용 계기 이름 · 단일 사전 (7장) |
| 모드 · 명령 우선순위 · 수동 시간 제한 · 개인 계정 | ✅ 자동 · 수동 · 비상 정지 · 10분 | 역할 4개 · 제어 토큰 · 리셋 ≠ 재시작 (8장) |
| 안전 분리 (BPCS ≠ SIS) · 비상 정지는 물리 버튼 | 화면 비상 정지 버튼 · 멀티탭 스위치 | 화면 버튼 이름은 "정지 요청" · 물리 차단 계층 (9장) |
| OT 보안 (IEC 62443 구역 · 통로) | 오프라인 핫스팟 · PIN | 구역도 · 자격 증명 점검표 (10장) |
| 디지털 트윈 · KPI 대시보드 | 3D 설계 도구 (three.js) | 2D 평면도 먼저 · KPI 표 · 다시 보기 (11장) |
| 예지 보전 · FDC (필터 막힘 추세) | 확장 D (선택) | 차압 ÷ 팬 출력 추세 · EWMA (12장) |
| 시운전 (FAT · SAT · IQ/OQ/PQ · 추적성) | ✅ 가짜 메가 · 시험 벡터 52개 · 시험 계획 | 요구사항 ID · 같은 시험 ID로 FAT → SAT · 사전 점검표 (13장) |

```mermaid
flowchart TB
  subgraph L3["L3 · 운영 관리 (분 ~ 일)"]
    R["📊 기록 · 보고서 · 출입 기록 · 감사 추적"]
  end
  subgraph L2["L2 · 감시 · 운전 (초)"]
    S["🖥 파이 · collector · 경보 · 관제 화면"]
  end
  subgraph L1["L1 · 제어 · 안전 (0.1초)"]
    P["🎛 메가 · 자동 제어 · 인터록 · 최종 판단"]
  end
  subgraph L0["L0 · 현장"]
    F["🌬 팬 · 🌡 펠티어 · 💧 가습 · 🚪 서보 문 · 센서"]
  end
  R --- S
  S <-->|"USB 시리얼 · 요청 / 응답"| P
  P <--> F
```

<sub>ISA-95 · Purdue 계층을 우리 규모로 그린 것 · SCADA를 L2에 두는지 L3에 두는지는 문헌마다 달라요 ([OPC ISA-95 요약](https://reference.opcfoundation.org/specs/OPC-10030/4.2.3) · [Fortinet Purdue](https://www.fortinet.com/resources/cyberglossary/purdue-model))</sub>

## 1. 현업 클린룸 관제(FMCS · EMS)가 하는 일

| 업계 공통 기능 | 대표 제품에서 확인한 것 | 우리 구현 | 우선순위 |
|---|---|---|---|
| 실시간 대시보드 · 추세 | TSI FMS · Vaisala viewLinc · PMS FacilityNet · Desigo CC | 관제 화면 L1 · 추세 (10분 · 1시간 · 전체) | 필수 |
| 경보 (묶음 · 확인 · 알림) | 모든 제품 · viewLinc는 경광등 · 릴레이까지 | 경보 목록 · 확인 · 셸빙 · 부저 (4장) | 필수 |
| 감사 추적 · 접근 통제 | Metasys MVE: 항목 · 시각 · 사용자 · 이전/새 값 · 주석 | `audit` 표 · 운영자 로그인 (5 · 8장) | 필수 |
| 보고서 | viewLinc: 최소 · 최대 · 평균 자동 보고서 | 세션 보고서 CSV (11장) | 전시 전 |
| 끊김 대비 | viewLinc: 로거가 수개월 저장 후 자동 업로드 · TSI: 단일 고장점 없음 | 메가는 파이 없이도 자동 운전 · 끊긴 구간 표시 | 필수 |
| 외부 연동 | OPC UA 서버/클라이언트 | 하지 않음 (개념만 · 7장) | 선택 |

- 규제 요구: 핵심 차압은 **연속 감시 · 기록**, 급기 고장 · 차압 저하는 **즉시 경고**, 경고는 **평가 없이 무시하지 않음** — [EU GMP Annex 1 §4.16](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf)
- 제품 근거: [TSI](https://www.bioprocessonline.com/doc/facility-monitoring-system-0002) · [Vaisala viewLinc](https://www.vaisala.com/en/viewlinc) · [PMS FacilityNet](https://www.pmeasuring.com/product/facility-net-monitoring-software/) · [Metasys MVE 감사 추적](https://docs.johnsoncontrols.com/bas/r/Metasys/en-US/Metasys-for-Validated-Environments-on-Site-Management-Portal-Product-Bulletin/13.0.50/Time-stamped-audit-and-event-trails)

> 💡 **모니터링 계획 한 장** (ISO 14644-2 순서): 감시 값과 이유 · 측정 방법 · 센서 정확도 · 위치 · 한계(Alert/Action) · 벗어나면 할 일 — 각 파트가 자기 값 줄을 채우는 표로 만들면 캡스톤 보고서에도 그대로 써요 ([ISO 14644-2 공개 발췌](https://cdn.standards.iteh.ai/samples/53393/bf697d9d95454b65945377ce053f4d09/ISO-14644-2-2015.pdf))

## 2. 층 나누기 — 메가가 최종 판단

| 기능 | 🎛 메가 (L1) | 🖥 파이 (L2~L3) |
|---|---|---|
| 인터록 · 비상 정지 | **소유 · 최종 판단** | 보여 주기 · 기록 |
| 자동 제어 (팬 · 펠티어 · 가습) | **소유** (0.1초) | 목표값을 "요청"만 |
| 에어샤워 순서 | **소유** | 시작 · 나가기 "요청" · 진행 표시 |
| 경보 (지연 · 추세) | 원래 값 · 이벤트 | **판정 · 상태 · KPI** |
| 시각 | 켜진 뒤 시간(`ms`) · 순번 | 실제 시각 (서버 시각) |
| 기록 · 감사 추적 · 보고서 | — | **소유** |
| 권한 | 명령 목록 · 범위 · 모드 검사 | 로그인 · 역할 |

- 왜 메가에: 두 시스템은 "한쪽이 완전히 무너져도 다른 쪽이 동작할 만큼" 독립해야 해요 ([Control Global](https://www.controlglobal.com/protect/safety-instrumented-systems/article/11382937/the-evolution-of-plant-automation))
- 클린룸의 안전 상태는 "전부 끄기"가 아니라 **"가압 유지"**일 수 있어요 — NIH 설계 기준은 고장 때도 가압이 가능한 한 유지되게 해요 ([NIH 기술 자료](https://orf.od.nih.gov/TechnicalResources/Documents/Technical%20Bulletins/19TB/APF%20Pressurization%20Part%20II%20September%202019-Technical%20Bulletin_508.pdf))
- 생존 신호: 끊김 판단은 주기의 3~5배가 흔한 관행 (업체 기술 블로그 · [근거](https://industrialmonitordirect.com/blogs/knowledgebase/implementing-heartbeat-bit-for-plc-scada-communication-monitoring)) → 우리 1초 · 3초는 이 범위 안

고장 때 동작표 💡 (메가 쪽 내용은 각 파트와 정함):

| 고장 | 🎛 메가 | 🖥 화면 | 기록 |
|---|---|---|---|
| 파이 멈춤 · USB 빠짐 (3초) | 자동 유지 · 수동 해제 · 새 출입 순서 시작 안 함 (진행 중이면 끝까지) | 다시 연결되면 끊긴 구간을 음영으로 | `link_lost` · `link_ok` |
| 차압 센서 이상 | 팬을 미리 정한 안전 출력으로 고정 (가압 유지 · 🌬 임건우가 정함) | 값 회색 + "센서 이상" | 경보 |
| 온습도 센서 이상 | 펠티어 · 가습 끔 · 팬은 유지 (🌡 허남현이 정함) | "센서 이상" | 경보 |
| 서보 움직임 시간 초과 | 순서 중단 · 분사 끔 | 에어샤워 고장 | 경보 |
| 비상 정지 | 9장 | 맨 위 띠 (first-out) | 이벤트 + 감사 |
| 전원 복귀 | **토 · 일에 정할 것**: 자동으로 시작할지 · 정지 상태에서 기다릴지 | 켜짐 이벤트 | 이벤트 |

## 3. 화면 — 고성능 HMI (ISA-101)

현업 원칙 ([ISA 기사](https://www.isa.org/web/acom/article/the-high-performance-hmi) · [Control.com "Going Gray"](https://control.com/technical-articles/going-gray/)):

| 원칙 | 뜻 |
|---|---|
| 스타일 가이드부터 | 첫 화면을 그리기 전에 색 · 글자 · 기호 · 경보 표시 규칙을 정함 |
| 회색이 정상 | 회색 바탕 · 낮은 채도 · 밝은 색은 이상일 때만 · 정상인데 빨강이 보이면 안 됨 |
| 색만으로 구분하지 않기 | 색 + 모양 + 글자 (색약 · 휴대폰 화면에서도) |
| 화면 4단계 | L1 전체 한눈에 (조작 없음) · L2 공정 단위 (주 화면) · L3 설비 상세 · L4 진단 |
| 아날로그 표시 | 정상 범위 띠가 있는 막대 · 한계선이 있는 추세 → 2초 훑어보면 상태를 앎 |

우리 화면 구성 💡 ([`control-system.md`](control-system.md) 7장의 화면 9개를 4단계로):

| 단계 | 화면 | 내용 |
|---|---|---|
| L1 | 🏠 한눈에 (휴대폰 한 화면) | B · D 구역 평면도 · 차압 · 먼지 · 온도 · 습도 막대 · 모드 · 미확인 경보 수 · 에어샤워 단계 |
| L2 | 🌬 공기 · 🌡 온습도 · 💨 출입 · 👁 비전 | 파트별 주 화면 · 추세 · 목표값 |
| L3 | 팬 · 펠티어 · 가습 · 문 2 · RFID · 초음파 · 카메라 | 설비 하나의 상세 · 수동 조작 (운영자) |
| L4 | ⚙️ 시스템 | 시리얼 연결 · `hb` (`loop` · `lmax` · `ram`) · 명령 · 응답 기록 · 원래 JSON · DB · 시각 상태 |
| 띠 | 🔔 경보 띠 (모든 화면 위) | 가장 높은 미확인 경보 · 개수 · 확인 버튼 |

스타일 가이드 v0 💡:

| 항목 | 규칙 |
|---|---|
| 바탕 · 글자 | 연회색 바탕 · 진회색 글자 · 정상 값은 회색 계열 |
| 경보 색 | 높음 빨강 · 중간 주황 · 낮음 노랑 · 정보는 파랑 (경보 아님) · 경보 색은 다른 용도로 쓰지 않음 |
| 경보 모양 | 우선순위마다 다른 아이콘 모양 + 글자 |
| 켜짐 · 꺼짐 | 빨강/초록 대신 채운 도형 / 빈 도형 + 글자 |
| 값 품질 | 끊김 · 오래됨 · 가짜 값은 회색 빗금 + 글자 (빈칸 금지) |
| 수동 · 우회 중 | 테두리 + 아이콘 + 글자로 계속 표시 |
| 표준 위젯 | 정상 범위 띠 막대 (Alert · Action 표시) + 10분 작은 추세 (목표값 · 한계선) |

## 4. 경보 — ISA-18.2 방식

현업 방식: 경보 원칙 문서 → 정리표(원인 · 결과 · 대응 · 허용 시간) → 상태 · 지연 · 셸빙 · 억제 → KPI 감시 ([ISA-18.2](https://www.isa.org/standard/isa-18-2) · [NIH 경보 관리](https://orf.od.nih.gov/TechnicalResources/Documents/Technical%20Bulletins/22TB/Alarm%20Management%20%20May%202022%20Technical%20Bulletin_508%20.pdf))

```mermaid
stateDiagram-v2
  state "정상" as N
  state "미확인 (부저)" as U
  state "확인됨" as A
  state "정상 복귀 · 미확인" as R
  state "셸빙 (시간 제한)" as S

  [*] --> N
  N --> U: 한계 넘음 + on-delay
  U --> A: 운영자 확인
  U --> R: 정상 복귀
  A --> N: 정상 복귀 + off-delay
  R --> N: 운영자 확인
  U --> S: 셸빙 (사유 · 높음 제외)
  S --> N: 시간 끝 · 다시 평가
```

<sub>상태 이름 · 부저는 미확인일 때만 ([ICONICS 상태도](https://documentation.iconics.com/v10.97.3/Content/Alarming/Alarm%20Server/Alarm%20References/alarm-state-transition-diagram.htm) · [OPC UA Part 9](https://reference.opcfoundation.org/specs/OPC-10000-9/4.8))</sub>

| 현업 숫자 · 관행 | 출처 |
|---|---|
| 한계는 **Alert(조기 경보)** · **Action(조치)** 2단계 · ISO 14644-2는 Action만 최소 요건 | [Annex 1](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf) · [ISO 14644-2](https://cdn.standards.iteh.ai/samples/53393/bf697d9d95454b65945377ce053f4d09/ISO-14644-2-2015.pdf) |
| 등급이 다른 방 사이 차압 10Pa 이상 (가이드) · FDA 10~15Pa | [Annex 1 §4.14](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf) · [ISPE](https://ispe.org/pharmaceutical-engineering/july-august-2024/room-differential-pressures-facility-design) |
| 잘 설계된 시스템은 ±2.5Pa 안에서 운전 · 예: 목표 약 15 · Alert 12.5 · Alarm 10Pa 미만 | [ISPE](https://ispe.org/pharmaceutical-engineering/july-august-2024/room-differential-pressures-facility-design) |
| 문 열림 때 잠깐 떨어지는 차압은 정상 → 기록만 · 경보는 "회복 안 됨" 같은 지속 이벤트에 | [Vaisala](https://www.vaisala.com/en/expert-article/cleanroom-differential-pressure-why-small-value-deserves-serious-attention) |
| 문 열림 지연: 상용 실압 모니터 기본 60초 (20~600초) · NIH 120초 이상 · 어떤 값이든 근거 문서 필요 | [Pressura RPM10](https://www.manualslib.com/manual/876855/Pressura-Rpm10.html?page=35) · [NIH](https://orf.od.nih.gov/TechnicalResources/Documents/Technical%20Bulletins/19TB/APF%20Pressurization%20Part%20II%20September%202019-Technical%20Bulletin_508.pdf) · Annex 1 §4.16 |
| 경보 KPI (EEMUA 191): 정상 때 10분에 1건 미만 · 우선순위 높음 5% · 중간 15% · 낮음 80% · 늘 떠 있는 경보 10개 미만 · 10분에 10건 넘으면 경보 홍수 | [ABB 백서](https://library.e.abb.com/public/72f20c70c7b44d889d463db81df5c38d/SCADA%20Alarm%20Management%20White%20Paper.pdf) · 홍수 기준은 검색 요약 (원문 확인 필요) |
| 신호 종류별 "표준 지연 시간"은 공개 자료에서 못 찾음 | 원문(ISA-TR18.2.3) 필요 |

경보 원칙 v0 💡:

| 원칙 | 내용 |
|---|---|
| 경보의 뜻 | 운영자가 **해야 할 일이 있는 것만** 경보 · 나머지는 "알림" |
| 우선순위 3단계 | 높음 · 중간 · 낮음 · 높음 · 중간은 확인 필수 · 부저는 미확인일 때만 |
| 셸빙 | 최대 15분 · 사유 필수 · **높음은 셸빙 불가** (Annex 1 "평가 없이 무시 금지"와 맞춤) |
| 문 열림 억제 | 문 열림 명령부터 "닫힘 + 회복 시간 + 여유"까지 차압 경보를 미룸 — 도어 센서가 없지만 메가가 문 상태(`door_out_open` · `door_in_closed` 같은 이벤트)를 알아서 상용 모니터의 "문 스위치 입력" 대신 써요 |
| 비상 정지 중 | 공정 경보는 억제 · "비상 정지" 하나만 first-out으로 |
| 다시 알림 | 오래 이어지는 높음 경보는 5분마다 다시 (제안) |
| KPI | 10분당 경보 수 · 홍수 구간 · 채터링 후보(1분에 3번 이상 · 제안) · 늘 떠 있는 경보 · 우선순위 분포 → 세션 보고서 |

경보 정리표 초안 💡 — **integration 줄만 값을 적고, 다른 파트 줄은 그 파트가 채워요**:

| 경보 | 한계 (제안) | 지연 | 우선순위 | 원인 | 대응 (허용 시간) | 억제 | 누가 정함 |
|---|---|---|---|---|---|---|---|
| 두 문 동시 열림 | 발생 즉시 | 0 | 높음 | 인터록 결함 (나면 안 됨) | 즉시 정지 검토 | 없음 | 🧩 |
| 출입 순서 시간 초과 | `seq_timeout` | 0 | 중간 | 사람이 안 들어옴 · 걸림 | 문 확인 (5분) | 비상 정지 | 🧩 |
| 메가 연결 끊김 | `hb` 3초 없음 | 0 | 높음 | USB · 펌웨어 · 파이 | 케이블 · 서비스 확인 (제어는 계속) | — | 🧩 |
| 메가 재시작 | `hello` 다시 받음 | 0 | 중간 | 전원 · 워치독 · 포트 다시 열기 | 원인 확인 | — | 🧩 |
| 센서 값 멈춤 | 60초 동안 변화 0 (제안) | — | 중간 | 센서 · 배선 | 점검 | — | 🧩 틀 · 값은 각 파트 |
| 시각 안 맞춤 | 켜진 뒤 시각 맞춤 전 | — | 낮음 | 파이에 RTC 없음 | 노트북 접속으로 맞춤 | — | 🧩 |
| 비전 인원 ≠ 카드 인원 | 차이가 30초 이어짐 (제안) | 30초 | 낮음 | 인식 오류 · 꼬리 물기 | 눈으로 확인 | 출입 순서 중 | 🧩 |
| 차압 낮음 Alert · Action | 🌬 정함 (참고: ISPE 예 12.5 · 10Pa) | 🌬 | 낮음 · 높음 | 팬 · 누설 · 문 | 🌬 | 문 열림 억제 | 🌬 임건우 |
| 먼지 높음 Alert · Action | 🌬 정함 (참고: 기준선 평균+3σ · +6σ) | 🌬 | 중간 · 높음 | 가압 상실 · 출입 오염 | 🌬 | 에어샤워 직후 | 🌬 임건우 |
| 온도 · 습도 벗어남 | 🌡 정함 (DHT11 분해능 1 → 데드밴드 1 이상) | 🌡 | 낮음 | 펠티어 · 가습 출력 | 🌡 | 켜진 뒤 예열 | 🌡 허남현 |

## 5. 기록 · 데이터 무결성

현업 원칙 — **ALCOA+** (누가 · 읽을 수 있게 · 그때 · 원본 · 정확하게 + 완전 · 일관 · 오래 · 언제든) ([MHRA 데이터 무결성 지침](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/687246/MHRA_GxP_data_integrity_guide_March_edited_Final.pdf))

| 원칙 | 현업 | 우리 적용 💡 |
|---|---|---|
| 감사 추적 | 누가 · 무엇을 · 언제 · 왜 + 이전/새 값 ([Annex 11](https://health.ec.europa.eu/system/files/2016-11/annex11_01-2011_en_0.pdf) · Metasys) | 모드 · 목표값 · 경보 한계 · 수동 명령 · 경보 확인/셸빙 · 시각 맞춤 · 로그인을 `audit`에 · 목표값 변경 · 셸빙은 **사유 필수** · 추가만 (지우지 않음) |
| 개인 계정 | 공유 계정은 읽기 전용일 때만 ([FDA Q&A](https://www.fda.gov/media/119570/download)) | 관람 = 공유 읽기 전용 · 조작 = 팀원 3명 각자 PIN (이름 대신 `op1`~`op3` 같은 표시 · `.env`) |
| 시각 | 시계 동기 · 시간대 명시 · 원천 시각과 서버 시각을 따로 ([OPC UA](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.3)) | 메가 `ms` + 파이 시각 둘 다 저장 · 시각 품질 `UNSYNCED` · `SYNCED` · `STEPPED` · 시간대 Asia/Seoul |
| 원래 기록 보존 | 이전 기록을 가리지 않음 | 시각을 맞춰도 **원래 시각은 덮어쓰지 않고** 보정값은 따로 계산 (결정 37) |
| 저장 방식 | 변화 보고(RBE) + 데드밴드(센서 정밀도 이하) + 1분 집계 · 차압은 "1분 또는 변화 중 더 촘촘한 쪽" ([AVEVA](https://cdn.osisoft.com/osi/presentations/2023-AVEVA-San-Francisco/UC23NA-3PGK04-AVEVA_Bregenzer_Brent-Exception-Compression-and-their-Impacts-On-PI-System-Performance.pdf) · NIH) | 1초 원래 값 그대로 + 1분 집계(최소 · 최대 · 평균) · 우리 규모는 저장 공간이 충분해서 RBE는 선택 |
| 백업 · 복원 | 복원 시험까지 (Annex 11 §7) | 세션마다 SQLite 백업 → 노트북 · 한 번은 복원 시험 |

저장 공간 (계산 · 추정): 값 40개 × 1초 × 8시간 = 하루 115만 줄 (값 하나 = 한 줄) · 줄당 약 50바이트면 약 58MB/일 → microSD에 충분

## 6. 에어샤워 — 현업 요건과 비교

| 현업 | 출처 | 우리 (v0.2) | 가져올 것 💡 |
|---|---|---|---|
| 두 문은 동시에 열리지 않음 | [Annex 1 §4.13](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf) · [Clean Air Products](https://www.cleanairproducts.com/documents/Clean_Air_Products_Files/Air_Showers/CAP701KD-LH-7372/Air%20Showers%20technical%20paper.pdf) | ✅ 순서 + 안전 감시 두 번 확인 | — |
| 한 문이 닫힌 뒤 다른 문까지 **시간 지연** | Annex 1 §4.13 | 닫힘 확인 뒤 바로 다음 → 💡 v0.3에 넣음 | `sh.ilk_s` (제안 1.5초 · 차압 회복을 보고 정함) |
| 분사 뒤 **퍼지** (오염 공기 빼기) | Clean Air Products: 분사 4~8초 + 퍼지 2~4초 | 분사 끝 → 안쪽 문 → 💡 v0.3에 넣음 | `sh.purge_s` (제안 3초) |
| 사이클 시간은 자료가 엇갈림 | 4~8초 (제조사) · 30~45초 ([Wikipedia](https://en.wikipedia.org/wiki/Air_shower_(room))) · 약 30초 최적 ([SST](https://sst.semiconductor-digest.com/?p=40860)) | `sh.blow_s` 기본 10초 (가정) | 모형에서 D 구역 먼지 감소를 재서 정함 (결정 26) |
| 에어샤워는 주로 **들어갈 때** | Clean Air Products · SST | ✅ 나갈 때 분사 없음 (결정 26) | 근거로 기록 |
| 사이클 중 표시등 · 끝나면 짧은 부저 · 비상 버튼 안팎 | Clean Air Products · Annex 1 (시각 · 청각 경고) | 상태 LED #1 (출입 순서 중 파랑 · 비상 정지 빨강 깜빡임 · 결정 39) | LED #1을 바깥문 옆에서 보이게 · 끝 알림은 LED 깜빡임 (부저는 부품 목록에 없음) |
| 비상 · 정전 때 **잠금 해제** | [Terra Universal](https://www.terrauniversal.com/cleanroom-airlocks.html) (검색 요약 · 원문 확인 필요) | 비상 정지 때 서보 힘 풀기 (문을 손으로) | 토 · 일에 확정 |
| 닫히는 문 경로에 사람이 있으면 다시 열기 | Clean Air Products | 없음 (도어 센서 없음) → 💡 v0.3은 닫힌 뒤 다시 확인해 감지가 바뀌었으면 다시 엶 | 닫는 중 초음파 감지가 바뀌면 다시 열기 검토 · 리밋 스위치는 나중에 (결정 23 · 26) |

## 7. 통신 · 데이터 모델

| 현업 | 우리 적용 💡 |
|---|---|
| OPC UA · Modbus · BACnet | **쓰지 않음** — 메가 한 대 · 오프라인 · Modbus는 폴링이라 변화를 밀어주기 어렵고 시각이 없음 ([NI](https://www.ni.com/en/shop/seamlessly-connect-to-third-party-devices-and-supervisory-system/the-modbus-protocol-in-depth.html)) · 개념만: OPC UA 품질 · 원천 시각 → 우리 `q` · `ms` |
| MQTT + Sparkplug: 끊김 알림(유언 메시지) · 순번 0~255 · 켜질 때 전체 상태(BIRTH) ([Sparkplug 3.0](https://sparkplug.eclipse.org/specification/version/3.0/documents/sparkplug-specification-3.0.0.pdf)) | 서비스 상태를 유지 메시지(retained) + 유언(LWT `offline`)으로 · 메가가 켜지면 `hello`(펌웨어 · 형식 버전) → 1초마다 `hb`(모드 포함)로 상태를 다시 앎 (✅) · 메가 줄에 순번 `seq`는 v0.3 후보 |
| 통합 네임스페이스(UNS) · 토픽 규칙: 소문자 · 상태는 retained · 이벤트는 비 retained · 버전 접두사 ([HiveMQ](https://hivemq.com/blog/mqtt-essentials-part-5-mqtt-topics-best-practices)) | 파이 안 토픽을 `cr/…` 한 곳에 정의 ([`pi/common`](../../pi/common)) · MQTT 브로커는 파이 안에서만 |
| 태그 사전 하나가 모든 곳의 원본 | [`pi/common/channels_placeholder.json`](../../pi/common/channels_placeholder.json) → 각 파트 이름이 정해지면 정식 사전으로 · 화면 이름 · 단위 · 한계 · 데드밴드를 한 파일에서 |
| 계기 이름 (ISA-5.1): PDT 차압 · AT 분석(먼지) · TT 온도 · ZI 위치 · YS 존재 ([Control.com](https://control.com/textbook/instrumentation-documents/instrument-identification-tags/)) | **표시용 별명**으로만: 예 `PDT-101` = B 구역 – 외부 차압 · `YS-211` = 에어샤워 사람 · `ZI-201/202` = 문 · 값 이름(`air.dp_pa` 등)은 각 파트가 정한 그대로 |

메시지 형식 v0.3 후보 (12/22 회의 뒤 · 시험 결과를 보고):

| 후보 | 이유 | 비용 |
|---|---|---|
| 메가 → 파이 줄에 `seq` (0~255 순환) | 줄이 빠졌는지 알 수 있음 (Sparkplug 방식) | 줄마다 약 9바이트 |
| `hello`에 현재 상태 전체 | 재연결 때 화면을 바로 채움 (BIRTH) | 켜질 때 한 번 |
| 줄 끝 체크섬 | 깨진 줄 구분 | JSON 파싱이 대부분 걸러서 실측 뒤 판단 |

## 8. 모드 · 명령 권한

| 현업 | 출처 | 우리 적용 💡 |
|---|---|---|
| PackML 모드 (생산 · 유지보수 · 수동) · 상태 17개 중 필요한 것만 | [PackML](https://beckhoff-usa-community.github.io/SPT-Libraries/References/PackML.html) | 메가 모드 3개 그대로 (자동 · 수동 · 비상 정지) · "시험(SIM)" 모드는 가짜 메가 연결로 대신 |
| 비상 정지 뒤 **리셋 ≠ 재시작** | [Control Design](https://www.controldesign.com/articles/2021/standards-and-options-for-e-stops/) | v0.2는 `reset` → 바로 자동 · **토 · 일에 정할 것**: `reset` → 정지 상태(준비) → `mode auto`로 시작하게 바꿀지 |
| 수동 조작은 시간이 지나면 자동 해제 · 우회(바이패스)는 승인 · 표시 · 기록 | [IEC 61511 해설](https://instrumentationtools.com/?p=69283) | ✅ 수동 10분 · 연결 끊기면 즉시 해제 · 화면 위 "수동 중" 띠 |
| 명령 우선순위 (BACnet 16칸: 안전 > 설비 보호 > 운영자 수동 > 자동) | [OPC BACnet](https://reference.opcfoundation.org/specs/OPC-30030/3.2.1) | 메가 출력마다 "안전 > 설비 보호 > 수동 > 자동" 순서로 판단 (모듈 `apply`가 거절하는 방식으로 이미 비슷) |
| 역할 · 재인증 · 사유 | Metasys MVE · Part 11 | 아래 역할표 |

| 역할 | 계정 | 할 수 있는 것 | 못 하는 것 |
|---|---|---|---|
| 👀 관람 | 공유 (로그인 없음) | 화면 보기 | 모든 조작 |
| 🧑‍🔧 운영 | 팀원 각자 PIN | 경보 확인 · 출입 나가기 버튼 · 자동 ↔ 수동 · 수동 조작 · 정지 요청 | 한계 변경 · 우회 |
| 🛠 엔지니어 | 팀원 각자 PIN | 목표값 · 경보 한계 변경 (사유) · 셸빙 · 시각 맞춤 | — |

> 💡 **제어 토큰**: 한 번에 한 화면만 조작 · 나머지 휴대폰은 보기만 (여러 휴대폰이 서로 다른 명령을 보내는 것 막기)

## 9. 안전 분리 · 비상 정지

| 현업 | 출처 |
|---|---|
| 기본 제어(BPCS)와 안전 계통(SIS)은 독립 · 기본 제어를 보호 계층으로 쓸 때는 효과를 10배 미만으로 가정 | [Control Global](https://www.controlglobal.com/protect/safety-instrumented-systems/article/11382937/the-evolution-of-plant-automation) |
| 비상 정지는 **물리 버튼** · 정지 범주 0 또는 1 · 모든 동작보다 우선 · 수동 리셋 뒤에만 재시작 · **화면 버튼은 비상 정지 요건을 못 채움** | [Control Design](https://www.controldesign.com/articles/2021/standards-and-options-for-e-stops/) |
| 정지 범주: 0 즉시 전원 차단 · 1 멈춘 뒤 차단 · 2 전원 유지한 채 제어 정지 | [Schneider](https://www.se.com/us/en/faqs/FA122781) |

우리 보호 계층 💡:

| 계층 | 우리 모형 | 범주 (비유) |
|---|---|---|
| 설계 | 팬 여유 · 문 틈 · 차압 목표 (결정 21) | — |
| 기본 제어 | 메가 자동 제어 | — |
| 경보 + 운영자 | 파이 경보 · 관제 화면 | — |
| 하드웨어 보호 | 퓨즈 7.5A · **멀티탭 A(12V) 끄기** (6구 2개 💡 결정 50 · 개별 스위치는 확인 필요 · 펌웨어와 상관없는 전원 차단 · [`power.md`](../../hardware/power.md)) | 0 |
| 메가 비상 정지 | 출력 안전 상태 · 서보 힘 풀기 · 상태 유지 (`estop`) | 1~2 |
| 화면 버튼 | 메가에 `estop` 요청 | 2 → 이름을 **"정지 요청"**으로 💡 |

> 💡 물리 비상 정지 버튼(메가 입력 · 남는 디지털 핀 하나 · [`pinmap.md`](../../hardware/pinmap.md)에서 확인)을 추가할지는 토 · 일에 · 지금은 멀티탭 스위치가 물리 차단

## 10. 보안 — 구역과 통로 (IEC 62443 개념)

```mermaid
flowchart LR
  Z3["Z3 · 노트북 · 휴대폰"] -->|"C2 · 파이 핫스팟 Wi-Fi · WPA2 · 웹만"| Z2["Z2 · 파이 서비스<br/>서버 · collector · DB · MQTT (파이 안 + 핫스팟은 비밀번호로 · 비전 파이용)"]
  Z2 -->|"C1 · USB 시리얼 · 명령 목록 · 범위 검사"| Z1["Z1 · 메가 · 센서 · 구동부"]
  NET["🌐 인터넷"] -.-x|"없음"| Z2
```

| 점검 💡 | 내용 |
|---|---|
| 기본 비밀번호 없음 | 파이 사용자 · 핫스팟 · 운영자 PIN 모두 고유 값 · 저장소에 올리지 않음 (`.env`) · 전시 뒤 바꿈 ([CISA](https://www.cisa.gov/sites/default/files/2023-12/SbD-Alert-How-Software-Manufacturers-Can-Protect-Customers-by-Eliminating-Default-Passwords-508c_0.pdf)) |
| 열린 문은 웹 + MQTT | MQTT는 파이 안 + 핫스팟 주소(10.42.0.1:1883 · 비밀번호 · 비전 파이용) · SSH는 전시 중 끄거나 키만 |
| 앱 통제 | 로그인 · 역할 · 세션 시간 제한 · 실패 기록 · 조작 속도 제한 |
| 메가도 스스로 검사 | 파이가 잘못돼도 명령 목록 · 범위 · 모드를 메가가 다시 확인 (✅ v0.2) |
| 전시 전 | 휴대폰에서 로그인 없이 조작 시도 → 거부 확인 |

## 11. 보여 주기 — 평면도 · KPI · 다시 보기

| 아이디어 💡 | 내용 | 시점 |
|---|---|---|
| 2D 평면도 (간이 디지털 트윈) | B · D 구역 · 두 문 · 팬 · 센서 위치에 실시간 값 · 문 움직임 · 비전 사람 위치(점만 · 얼굴 저장 안 함) | S3 |
| KPI 표 | 차압 범위 안 비율 · 문 열림 뒤 회복 시간 · 10분당 경보 · 평균 확인 시간 · 에어샤워 사이클 수 · 연결 가용도 · MTBF/MTTR | S4 |
| 에어샤워 상태 타임라인 | 사이클 중 · 대기 · 고장 · 정비 · 시험을 막대로 (SEMI E10 분류 방식) | S4 |
| 다시 보기 | 저장된 기록을 10배속으로 → 발표 때 이상 사례 보여 주기 | S5 |
| 3D | 기존 three.js 설계 도구 모델 위에 값 · 2D가 끝난 뒤 | S5 |

## 12. 예지 보전 — 필터 막힘 · 성능 저하 추세

| 지표 💡 | 계산 | 뜻 | 누가 |
|---|---|---|---|
| 가압 효율 | 차압 ÷ 팬 출력 (같은 출력끼리) | 천천히 떨어지면 필터 막힘 · 누설 | 🌬 데이터 · 🧩 계산 |
| 팬 회전수 ÷ 출력 | rpm ÷ % | 떨어지면 부하 증가 | 🌬 · 🧩 |
| 제습 속도 | 고정 출력에서 습도 변화율 | 떨어지면 성능 저하 | 🌡 · 🧩 |
| 에어샤워 먼지 감소율 | (전 − 후) ÷ 전 | 떨어지면 분사 · 필터 문제 | 🌬 · 🧩 |

- 방법: 예측과의 차이를 **EWMA**(λ 0.2 · 3σ)로 감시 → 낮은 우선순위 "정비 알림" ([NIST 핸드북](https://itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm)) · 정상 데이터가 모이면 IsolationForest 같은 신규성 탐지 (선택)
- 실험 아이디어 (발표용): 필터 일부를 종이로 가리기 · 문 살짝 열어 두기 → 얼마나 빨리 잡는지

## 13. 시운전 — FAT · SAT · 추적성

| 현업 | 우리 적용 |
|---|---|
| FAT(공장 시험) → SAT(현장 시험) · 같은 시험을 두 번 ([Annex 15](https://health.ec.europa.eu/system/files/2016-11/2015-10_annex15_0.pdf)) | ✅ 가짜 메가로 FAT (지금) → 실제 메가로 같은 시험 벡터 = SAT (T5) |
| 요구사항 → 기능 → 시험 → 추적표 · 자동 추적 ([GAMP 5 2판](https://ispe.org/pharmaceutical-engineering/january-february-2023/what-you-need-know-about-gampr-5-guide-2nd-edition)) | 💡 요구사항 ID (예: `REQ-AS-01` 두 문 인터록) → 시험 코드에 표시 → 추적표 CSV 자동 생성 |
| IQ (설치) · OQ (동작) · PQ (실사용 성능) | 💡 IQ: 배선 = 도면 · 펌웨어 버전 · 센서 영점 · OQ: 인터록 · 경보 · 모드 · 연결 끊김 · 비상 정지 · 출입 · PQ: 30분 연속 + 10분마다 출입 1회 · KPI 확인 |
| 매일 시작 전 점검 | 💡 사전 점검 스크립트 항목: 메가 `hello` · 펌웨어 버전 · 센서 범위 · 값 멈춤 · 시각 맞춤 · 저장 공간 · 서비스 · 경보 경로 · (수동) 정지 요청 · 에어샤워 1사이클 → 결과를 감사 기록으로 |

인터록 목록 💡 (시험 ID는 [`test-plan.md`](test-plan.md) · 벡터와 연결):

| ID | 조건 | 동작 | 시험 |
|---|---|---|---|
| I-01 | 한 문이 열린 채 다른 문 열기 | 거부 `interlock` | 벡터 `interlock` · `dup_rejected` |
| I-02 | 한 문이 닫힌 뒤 지연 전에 다른 문 | 거부 | v0.3 (`sh.ilk_s`) |
| I-03 | 문이 열렸는데 분사 | 거부 | v0.3 후보 |
| I-04 | 수동 중 파이 연결 끊김 | 수동 해제 · 자동 유지 | 벡터 `link_lost` |
| I-05 | 비상 정지 중 명령 | `reset` 외 거부 | 벡터 `estop_blocks_*` |
| I-06 | 펠티어 과열 · 결빙 · 키트 팬 정지 | 펠티어 끔 | 🌡 허남현 |

## 14. 우리 프로젝트에 가져올 순서

| 순서 | 무엇 | 시점 | 상태 |
|---|---|---|---|
| 1 | 가짜 메가 FAT · 시험 벡터 · 사전 점검 | 지금 | 🔨 |
| 2 | 화면 스타일 가이드 v0 · L1~L4 · 경보 띠 | S1 화면 | 💡 |
| 3 | 경보 원칙 · 정리표 (integration 줄) · 문 열림 억제 · 셸빙 규칙 | S1~S3 | 💡 |
| 4 | 감사 추적 (사유) · 원천/서버 시각 · 시각 품질 · 개인 PIN | S1~S2 | 💡 |
| 5 | 에어샤워 `ilk_s` · `purge_s` · 표시 규칙 · 비상 때 해제 | v0.3 · G3 | 💡 |
| 6 | 모니터링 계획 한 장 (각 파트 줄) · 경보 정리표 (각 파트 줄) | G2 | 💡 각 파트 |
| 7 | KPI · 세션 보고서 · 2D 평면도 · 상태 타임라인 | S3~S4 | 💡 |
| 8 | 예지 보전 지표 · EWMA · 고장 주입 실험 | 데이터가 쌓인 뒤 | 선택 |
| 9 | IQ/OQ/PQ 점검표 · 요구사항 ID · 자동 추적표 | G3~G4 | 💡 |
| 10 | 3D · 다시 보기 · OPC UA 읽기 전용 데모 | G4 · 여유가 있으면 | 선택 |

## 15. 토 · 일에 정할 것 (조사에서 나온 질문)

| 질문 | 선택지 | 현업 쪽 근거 |
|---|---|---|
| 전원이 다시 들어오면? | (A) 바로 자동 운전 · (B) 정지 상태에서 운영자 시작 기다림 | "가압 유지" (NIH) ↔ "예기치 않은 재시작 막기" (비상 정지 규칙) |
| 비상 정지 뒤 `reset`은? | (A) 지금처럼 바로 자동 · (B) 준비 상태 → `mode auto`로 시작 | 리셋 ≠ 재시작 (Control Design) |
| 비상 정지 때 서보 문은? | (A) 힘 풀기 (손으로 열림 · 지금 설계) · (B) 그 자리에 고정 | 비상 · 정전 때 잠금 해제가 기본 (Terra · 원문 확인 필요) |
| 나갈 때 짧은 퍼지? | (A) 없음 (결정 26 그대로) · (B) 약한 팬 몇 초 | 에어샤워는 주로 들어갈 때 |
| 물리 비상 정지 버튼 · 문 리밋 스위치? | 지금 없음 (멀티탭 스위치 · 서보 시간 판단) · 나중에 추가 | 화면 버튼은 비상 정지가 아님 · 도어 센서는 결정 23 · 26 |
| 화면 "비상 정지" 버튼 이름 | "정지 요청"으로 바꿀지 | Control Design |
| 연결 끊김 판단 시간 | (A) 3초 (지금 · 주기의 3배) · (B) 5초 (5배 · USB 잡음에 덜 민감) — T5에서 실제 끊김 빈도를 보고 | 주기의 3~5배 관행 (업체 블로그) |

## 🔗 관련

- 관제 설계 → [`control-system.md`](control-system.md) · 메시지 형식 → [`interface.md`](interface.md) · 메가 본 코드 틀 → [`mega-framework.md`](mega-framework.md) · 에어샤워 → [`air-shower.md`](air-shower.md) · 시험 → [`test-plan.md`](test-plan.md) · 로드맵 → [`roadmap.md`](roadmap.md)
- 주요 출처: [EU GMP Annex 1](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf) · [Annex 11](https://health.ec.europa.eu/system/files/2016-11/annex11_01-2011_en_0.pdf) · [Annex 15](https://health.ec.europa.eu/system/files/2016-11/2015-10_annex15_0.pdf) · [ISPE 실 차압](https://ispe.org/pharmaceutical-engineering/july-august-2024/room-differential-pressures-facility-design) · [NIH 가압](https://orf.od.nih.gov/TechnicalResources/Documents/Technical%20Bulletins/19TB/APF%20Pressurization%20Part%20II%20September%202019-Technical%20Bulletin_508.pdf) · [ISA 고성능 HMI](https://www.isa.org/web/acom/article/the-high-performance-hmi) · [ABB 경보 관리 백서](https://library.e.abb.com/public/72f20c70c7b44d889d463db81df5c38d/SCADA%20Alarm%20Management%20White%20Paper.pdf) · [MHRA 데이터 무결성](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/687246/MHRA_GxP_data_integrity_guide_March_edited_Final.pdf) · [Sparkplug 3.0](https://sparkplug.eclipse.org/specification/version/3.0/documents/sparkplug-specification-3.0.0.pdf) · [Control Design 비상 정지](https://www.controldesign.com/articles/2021/standards-and-options-for-e-stops/) · [Clean Air Products 에어샤워](https://www.cleanairproducts.com/documents/Clean_Air_Products_Files/Air_Showers/CAP701KD-LH-7372/Air%20Showers%20technical%20paper.pdf)
