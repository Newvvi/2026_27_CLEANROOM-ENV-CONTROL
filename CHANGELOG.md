# 📜 CHANGELOG

> 단계가 끝날 때마다 릴리스(`v0.1` …)를 만들고 여기에 요약해요 · 자세한 이유는 [결정 로그](docs/decisions/README.md) · 파트별 진행은 [`parts/<파트>/LOG.md`](parts)

## 🏷 릴리스 계획

| 버전 | 단계 | 시점 |
|---|---|---|
| `v0.1` | ⚡ 0차 전기 완료 | 전기 부품 도착 뒤 |
| `v0.2` | 📊 1차 측정 | 1/15 목표 |
| `v0.3` | 🎛 2차 우드락 구성 | 2월 |
| `v1.0` | 📦 3차 본체 · 시연 | 3월 이후 (캡스톤 디자인) |

## 🔜 미출시

### 2026-12-22
- 📐 **설계 v4.1** 💡 ([결정 53 ~ 56](docs/decisions/README.md) · **[v4 → v4.1에서 바뀐 것 29개와 도면별 반영 여부](hardware/design/CHANGES_v4.1.md)**): 메인 센서 AHT20+BMP280을 작업 높이 한가운데로 옮기고 크게 표시 · 센서 17 → 12개 (DHT11 6 → 3 · MQ-135 3 → 2 · BH1750 뺌)와 이름 통일 ([`sensors.md`](parts/integration/sensors.md)) · 에어샤워실 평평한 바닥, 배기 그릴 2개, 뒷벽 구멍 25개, 바깥 팬 상자, 갈아 끼우는 필터 ([`air-shower.md`](parts/integration/air-shower.md)) · 펠티어 키트 구멍 7.4 × 7.9 · 공기 흐름 화살표 뺌
- 🔌 전기 전체 도면 v4.1 (`wiring_v4.1_full_*`): 센서 레일 13 → 9곳 · 메인 센서 표시 · 비는 핀 D22 · D24 · D37 · A3
- 🐛 3D 도구: 전에 저장된 예전 배치가 새 파일을 가리던 문제를 고침 (저장 칸을 버전마다 나눔) · 제목에 버전과 고친 날짜 표시
- 🛠 `sensor_table.py` (센서 표) · `changes.py` (바뀐 것이 도면마다 들어갔는지 파일을 열어 확인) 추가 · 관제 화면 센서 이름을 새 이름으로 맞춤 (연습용 값)
- 📐 설계 v4 💡 ([결정 45 ~ 49](docs/decisions/README.md)): 리턴 플랩을 치우친 축 + 아래 스토퍼로 ([`return-flap.md`](parts/integration/return-flap.md)) · 나가기 RC522 #2 · 문 안내 LED · 출입 순서 v0.3 ([`air-shower.md`](parts/integration/air-shower.md)) · 에어샤워 팬 흡입구 Ø11 · 외부 HQ 카메라 자리 · 장비 모형과 사람 뺌 · 제어부 20 × 12 × 11 2층 · `gen_design_v4.js` · `design_v4.json` · 3D 도구 · 그림 4장
- 🧱 설계 v4 받침 · 가스 센서 💡 ([결정 51 · 52](docs/decisions/README.md)): 가습실은 우드락 다리, 급수병은 우드락 기둥으로 아래에서 받침 · 키트 벽 아크릴 5T → 우드락 2겹 · MQ-135 ③ 책상 위 → 청정 구역 · 5mm 우드락 3 → 4장
- 🔌 전기 전체 도면 v4 (`wiring_v4_full_*`): 그림 ④에 RC522 #2와 문 안내등 · 멀티탭 8구 1개 → **6구 2개** (A 12V · B 5V와 파이 · [결정 50](docs/decisions/README.md)) · 나머지 ⓪ ~ ③ 배선은 v3.8과 같음 · 핀맵 · 전원 · 배선 길이 · 재단표 · 리본 v4로 다시 계산
- 🔁 출입 순서 검사 도구 [`airlock_check.py`](pi/tools/airlock_check.py): v0.2는 사람이 갇히는 경우가 있고 v0.3은 문제 0 (모형 계산 · 실물 시험 아님)
- 🧪 공정 기준표 💡 ([결정 44](docs/decisions/README.md) · [`process-basis.md`](parts/integration/process-basis.md)): 노광 공정 기준 · 먼지 개수 값 2개 추가 · 결과 숫자는 AHT20 · 습도 낮음 경보 30 → 40%
- ⚡ 전기 전체 도면 v3.8: NTC 써미스터 MF5A-3 10K ×2 (+ 쪽 10kΩ · − 쪽 Mega GND) 반영 · DHT11 번호를 3D와 같게 (S6 공기 정화부 D36 · S4 에어샤워실 D37 · S5 외부 D40)

- 📦 부품 확인 결과 반영 (박지원): HEPA는 임건우가 구매함 · 가습 심지 · 부직포 · 얇은 수축 튜브는 직접 만듦 · LED와 신호선은 있는 것으로 씀 · 정면 투명판은 보류 · 금액은 그대로 195,935원
- 📦 NTC 써미스터 MF5A-3 10K 5% 2개 구매 반영: 1,800원 · 박지원 124,300원 · 합계 195,935원 ([`purchases.md`](hardware/purchases.md)) · 전기 문서의 'NTC 미정'을 구매한 제품으로 고침
- 📦 부품 결제 완료 반영: 박지원 122,500원 · 임건우 71,635원 · 합계 194,135원 ([`purchases.md`](hardware/purchases.md)) · `bom.md`에 '주문 완료' 상태와 '아직 안 산 것' 표 추가 · 레버 수를 도면 v3.8에 맞춤 · 6구 멀티탭 2개 · 만능기판 3개 받음
- 🔌 전기 전체 도면 v3.8 💡: 모든 부품을 + 쪽 · − 쪽으로 나눈 5장 + PDF (`wiring_v3.8_full_*` · `gen_wiring_full_v3.8.py`) · 쿨링 키트 JK-A-CH1의 두 팬은 키트 쪽 3구 레버 2개에서 모음 · 16AWG 파랑 + · 검정 − · 파이 GPIO 핀 번호 (RC522 · AHT20+BMP280 💡) · power · pinmap · electrical-prep · 배선 길이 (harness) v3.8
- 📐 설계 v3.8 ([결정 43](docs/decisions/README.md)): 펠티어 키트 SZH-CO001 → JK-A-CH1 ×2 + TEC1-12706 ×2 · 키트마다 팬 2개 · 상단 오른판 아크릴 5T 💡 · `gen_design_v3.8.js` · `design_v3.8.json` · 3D 도구 · `design_latest.json` · `overview_v3.8.png` · 재단표 T4
- 📦 부품 목록에 12/22 구매 묶음 반영: 레버 · 16AWG 전선 · 퓨즈 · 어댑터 수량과 금액 · AHT20+BMP280 추가
- 📐 설계 v3.7 ([결정 42](docs/decisions/README.md) 💡): 하부 리턴 높이 6 → 8cm · 재순환 주름관 안지름 7cm · 순환 팬 없음 · 바닥 바늘구멍 16개와 에어샤워 먼지 받이 뺌 · 안쪽 전체 높이 72.5cm · `gen_design_v3.7.js` · `design_v3.7.json` · 3D 도구 · `design_latest.json` · `overview_v3.7.png`
- 🔌 배선도 v3.7 💡: 가습실 팬을 5V 충전기에서 팬 보드 12V로 옮김 (12V 80×80×20mm · 0.2A · 2선) · 멀티탭 6구 비움 · 그림 5장 (`wiring_v3.7_*` · v3.6 그림은 그대로 보관)
- 🪚 우드락 재단표 · 배선 길이 · 카메라 리본을 v3.7 숫자로 다시 계산
- 🗓️ 12/22 회의 정리 추가 ([`meeting-2026-12-22.md`](parts/integration/meeting-2026-12-22.md)) · 12/21까지 바뀐 것에 맞춰 전기 준비 · 전원 · 부품 · 로드맵 문서의 옛 값 고침

### 2026-12-21

- 🔌 AOD4184 배선을 판매자 배선도대로 고침: 전원 + · 부하 − · 전원 −, − 쪽만 끊음 · 레버 커넥터를 일체형 (PCT-212 · 213 · 214)으로
- 📐 설계 v3.6: 청정 구역(B) 24 × 20 × 20 기준으로 전체 재설계 ([결정 41](docs/decisions/README.md)) · `gen_design_v3.6.js` · `design_v3.6.json` · 3D 도구 · `design_latest.json` 갱신
- 🪚 우드락 재단표를 v3.6 숫자로 다시 뽑음 (`cut_sheet.py`가 뚫을 곳을 설계 JSON에서 읽도록 바꿈 · 장수 4 → 3장 계산값)
- 🔌 배선도 v3.6 (결정 40 💡): 보유 부품 기준 콘덴서 교체 · 팬 12V 줄 2A 퓨즈 · TACH 직렬 10kΩ 보호 · 헤더 GND 표시 · 그림 5장 (`wiring_v3.6_*`) · power · pinmap · bom · electrical-prep 갱신 (v3.5 그림은 그대로 보관)
- 🗂 저장소 전체 v3.6 맞춤: 메인 README 구조 그림 · 구역 크기 표 · 배선도 링크를 v3.6으로 · 정면도 · 측면도를 설계 데이터에서 만드는 `overview.py` 추가 (`overview_v3.6.png`) · 배선 길이 표 · 카메라 리본 계산을 설계 JSON에서 치수를 읽도록 바꿔 v3.6로 다시 계산 (v3.5로 돌리면 옛 숫자 그대로) · 비전 모형 평면 38 × 20 · 3D 23번 라벨 (퓨즈 홀더) · 펌웨어 · 파이 주석의 설계 버전

### 2026-12-16

- 🐙 저장소 구조: 파트별 집 `parts/` · 파트 브랜치 3개 · `AGENTS.md`(AI 공통 규칙) · `CONTRIBUTING.md`
- 📂 폴더 이동: `firmware/test/<부품>` → `firmware/<파트>/<부품>` · `pi/test/*` → `pi/access` · `pi/camera` · `data/<파트>/`
- 🧭 결정 30~32: 학교 지원 확인 뒤 국내 조달 · 12/21 시작 · 노션 역할 관리 · 12월 정기 회의는 화요일
- 👁 비전 재실 관제 계획 (`parts/integration/vision.md` · 🧭) · 설계 v3.5 (22번 카메라 역할 · 25번 카메라 리본 경로) · 결정 33 · 34 💡

### 2026-12-04

- 배선도 v3.5 (용도별 어댑터 전원) · 부품 목록 · 결정 로그를 노션에서 GitHub으로 이전

### 2026-12-02

- 설계 v3.4 (제습 통로 · 가습실 문 · 가습실 팬 80mm) · 12/02 회의 반영 (일정 · 목표 수치 · 도어 센서 · 버튼 삭제)

### 2026-12-01

- 🧊 3D 설계 도구 공개 (GitHub Pages) · 설계 v3.3 JSON

### 2026-11-28

- 설계 v3.3 (README · 핀맵 · 전원 · 도면 미리보기) · CODEOWNERS

### 2026-11-24

- 단계 · 파트 기준 · 센서 시험 폴더 · 라벨 설정 스크립트

### 2026-11-23

- 저장소 시작
