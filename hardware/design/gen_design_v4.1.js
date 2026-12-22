const fs = require('fs');
const THREE = require('three');
const objs = [];
let n = 0;
const R = v => Math.round(v * 100) / 100;
const C = {
  air: '#2b7bd6', water: '#1a9e6e', door: '#e8891c', stop: '#c92a2a', cold: '#8cc3ee', hot: '#f0907a',
  thMain: '#0b5563', th: '#3bc9db', pm: '#7a4fc4', dp: '#d6336c', ntc: '#f59f00', us: '#364fc7', opt: '#868e96', cam: '#222', servo: '#333',
  wood: '#d9c27a', rail: '#6c757d', bottle: '#a5d8ff', gasket: '#495057', alu: '#ced4da', mq: '#e67700', deco: '#f1f3f5'
};
function add(part, name, type, x, y, z, sx, sy, sz, color, extra) {
  const o = Object.assign({ id: 'o' + (++n), name, part, type, x: R(x), y: R(y), z: R(z), sx: R(sx), sy: R(sy), sz: R(sz), rx: 0, ry: 0, rz: 0, color, op: 1 }, extra || {});
  ['rx', 'ry', 'rz'].forEach(k => { o[k] = R(o[k]); });
  objs.push(o);
  return o;
}
const zone = (part, name, x0, y0, z0, x1, y1, z1, color, op, extra) =>
  add(part, name, 'zone', (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, color || '#aac4e0', Object.assign({ op: op || 0.14 }, extra || {}));
/* 벽 문: 벽 x=xw, 경첩 z=z0, 폭 w(z), 높이 h, 열리는 쪽 dir(-1: -x, +1: +x) */
function wallDoor(part, name, xw, yc, z0, w, h, dir, deg, extra) {
  const t = deg * Math.PI / 180;
  return add(part, name, 'box', xw + dir * (w / 2) * Math.sin(t), yc, z0 + (w / 2) * Math.cos(t), 0.5, h, w, C.door, Object.assign({ ry: dir * deg }, extra || {}));
}
/* 문틀 턱 (닫힌 문이 반대쪽으로 밀리지 않게 · 패킹 자리): 자유단 세로 + 위 가로 */
function doorLip(part, xw, side, z0, w, yb, h) {
  const x = xw + side * 0.45;
  add(part, '문틀 턱 (자유단)', 'box', x, yb + h / 2, z0 + w - 0.3, 0.4, h, 0.8, C.stop);
  add(part, '문틀 턱 (위)', 'box', x, yb + h - 0.3, z0 + w / 2, 0.4, 0.6, w, C.stop);
}
function flap(part, name, x0, y, zc, w, d, deg, extra) {
  const t = deg * Math.PI / 180;
  return add(part, name, 'box', x0 + (w / 2) * Math.cos(t), y + (w / 2) * Math.sin(t), zc, w, 0.5, d, C.door, Object.assign({ rz: deg }, extra || {}));
}
function seg(part, name, a, b, d, color, extra) {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b);
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize());
  const e = new THREE.Euler().setFromQuaternion(q, 'XYZ');
  const c = A.clone().add(B).multiplyScalar(0.5);
  return add(part, name, 'cyl', c.x, c.y, c.z, d, A.distanceTo(B), d, color, Object.assign({ rx: e.x * 180 / Math.PI, ry: e.y * 180 / Math.PI, rz: e.z * 180 / Math.PI }, extra || {}));
}
function path(part, name, pts, d, color) {
  let k = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    if (new THREE.Vector3(...pts[i]).distanceTo(new THREE.Vector3(...pts[i + 1])) < 0.01) continue;
    seg(part, name + ' ' + (++k), pts[i], pts[i + 1], d, color);
  }
}
function ring(part, name, cx, y, cz, w, d, bar, h, color) {
  add(part, name + ' 앞', 'box', cx, y, cz + d / 2 - bar / 2, w, h, bar, color);
  add(part, name + ' 뒤', 'box', cx, y, cz - d / 2 + bar / 2, w, h, bar, color);
  add(part, name + ' 왼쪽', 'box', cx - w / 2 + bar / 2, y, cz, bar, h, d - 2 * bar, color);
  add(part, name + ' 오른쪽', 'box', cx + w / 2 - bar / 2, y, cz, bar, h, d - 2 * bar, color);
}
const T5 = Math.tan(5 * Math.PI / 180);
const f = v => String(R(v));

/* ---------- 치수 (cm) ----------
   v4.1 (12/22): 처음 v4(main에 합친 것) 뒤에 바뀐 것을 모두 모은 버전 · 목록은 hardware/design/CHANGES_v4.1.md
   · 6구 멀티탭 2개 · 가습실 다리판 · 급수병 기둥 · 상태 LED #1 · 센서를 목적별로 다시 정리 (AHT20+BMP280 = 메인 · DHT11 3 · MQ-135 2)
   · 외기 센서(온습도 S4 · 가스 S5 · 먼지 S8)는 윗면 외기 흡입구 쪽에 모음
   · 가습실 문 옆 바람 화살표 2개 뺌 · 펠티어 키트 벽 구멍을 스펀지 크기에 맞춤
   · 에어샤워실(19 · 20)을 실제 반도체 에어샤워 방식으로: 평평한 바닥 · 구멍 벽 노즐 · 벽 아래 배기 그릴 · 팬은 뒷벽 밖 상자 (박지원 12/22 "팬을 바깥으로 빼서 추가 공간을 설계해")
   v4 (12/22): 리턴 플랩(16)을 끝 경첩 → 가운데에서 3mm 치우친 축 + C 쪽 스토퍼로 (박지원 12/22) · 구역 치수는 v3.8 그대로
   · 장식(미니어처 장비 M1 ~ M3 · OHT 레일 M4 · 방진복 작업자 M5) 모두 뺌: "지금은 구현을 우선으로 할게" (박지원 12/22) · 되살릴 때는 v3.8 참고
   · 💡 제안 (박지원 "임의로 우선 편성"): 구멍 6×5 ×3을 앞 2개 · 뒤 1개로 나눠 놓음 · 바닥 5T 아래에 문틀을 매달고 SG90은 바닥 밑(C) · 계산은 tools/return_flap.py
   · 제어부(23)를 20×12×11 2층으로 넓혀 메가 · 파이 · 보드를 실제 크기로 넣고 멀티탭 · 어댑터(27)를 뒤에 둠 · 카메라 리본 선(25)은 뺌: "선은 그리지 말고" (박지원 12/22)
   · 외부 사람 감지 카메라(30)는 실제 크기의 전시 배치로 따로 넣고 처음에는 숨김
   · 받침 (박지원 12/22 "둘 다 반영해"): 우드락 벽에 ㄴ 받침을 거는 대신 아래에서 받침 — 가습실(9)은 팬 판 위 우드락 2겹 다리, 급수병(11)은 책상부터 올라오는 9×9 우드락 기둥
     · 키트 벽(4 · 7)은 우드락 2겹(1cm) + 알루미늄 ㄴ자 앵글 + 넓은 와셔 💡 · 바깥 먼지 센서 S8은 기둥 자리를 비우려고 왼벽 → B 뒷벽 밖으로
   · MQ-135 ③(S15)을 책상 위 → 청정 구역 바닥, 리턴 플랩 3 옆으로 (박지원 12/22 "둘 다 반영해" · 가스 담당 임건우 확인 필요)
   v3.8 (12/22): 펠티어 키트 2개를 오픈하드웨어 JK-A-CH1 + TEC1-12706으로 바꿈 (박지원 12/22 · 치수는 판매자 그림) · 구역 치수는 v3.7 그대로
   · 큰 방열판 100×95×25 + 90mm 팬 · 작은 방열판 45×65×30 + 40mm 팬 (키트마다 팬 2개)
   · (v3.8의 제안: 상단 오른판 투명 아크릴 5T → v4에서 우드락 2겹 + 넓은 와셔로) · 큰 방열판 위아래 알루미늄 ㄴ자 앵글 · 얇은 패드 · 알루미늄 덧판은 뺌 (열이 벽으로 번짐)
   v3.7 (12/22): 하부 리턴(C) 높이 6 → 8 · 재순환 주름관 안지름 7 · 순환 팬 없음 · 바닥 바늘구멍 16개 삭제 · 에어샤워실 먼지 받이 삭제 (박지원 12/22)
   · C 위쪽은 모두 2cm 올라감 (안쪽 전체 높이 70.5 → 72.5)
   · 💡 제안: 에어샤워실 바깥벽 아래 10×2 배기구(부직포) · 주름관 위쪽은 납작 구멍 14×2.8 + 변환 상자 · 가습실 팬 12V 80×80×20
   v3.6 (12/21): 청정 구역(B)을 기준으로 전체를 다시 맞춤 — B 안쪽 24(가로 x) × 20(세로 z) × 20(높이 y)
   · 가로 24 = P12 Pro 2개(12 + 12) · 세로 20 · 높이 20 (박지원 12/21)
   · 에어샤워 폭 14 · 리턴 높이 8 (v3.6은 6) · HEPA 2 · 분배 5 · 팬 2.5 · 상류 챔버 높이 35는 부품 크기로 정해져서 그대로 둠
   · 상류 챔버 안 장치는 오른쪽 벽(x = WT) · 챔버 바닥(y = yF1) 기준 거리를 v3.5와 같게 유지 */
const WB = 24, WD = 14, WT = WB + WD, D = 20, z0 = D / 2;
const hC = 8, hB = 20, hH = 2, hDist = 5, hFan = 2.5, hA = 35;
const yB0 = hC, yB1 = yB0 + hB;      // 8 ~ 28
const yH1 = yB1 + hH;                // 30
const yD1 = yH1 + hDist;             // 35
const yF1 = yD1 + hFan;              // 37.5
const yA1 = yF1 + hA;                // 72.5
const xR = v => WT - (40 - v);       // v3.5에서 오른쪽 벽(x 40) 기준이던 x → 새 오른쪽 벽 기준
const yA = v => yF1 + (v - 45.5);    // v3.5에서 상류 챔버 바닥(y 45.5) 기준이던 y → 새 바닥 기준

/* ---------- 구역 (재질 표시) ---------- */
zone('구역', 'A 상류 챔버', 0, yF1, -z0, WT, yA1, z0, null, null, { dim: `A 상류 챔버 ${WT}×${D}×${hA} · 포맥스 5T + 정면 아크릴 · 오른판 우드락 2겹 (제안)` });
zone('구역', '분배 공간', 0, yH1, -z0, WB, yD1, z0, '#c9d9ee', null, { dim: `분배 ${WB}×${D}×${hDist} · 포맥스 + 정면 아크릴` });
zone('구역', 'B 청정 구역', 0, yB0, -z0, WB, yB1, z0, '#b8d8f0', null, { dim: `B 청정 구역 ${WB}×${D}×${hB} · 정면 아크릴 + 포맥스 · 실리콘 밀봉 (v3.6 기준 치수)` });
zone('구역', 'C 하부 리턴', 0, 0, -z0, WB, hC, z0, null, null, { dim: `C 리턴 ${WB}×${D}×${hC}` });
zone('구역', 'D 에어샤워실', WB, yB0, -z0, WT, yB1, z0, '#e6d3b5', null, { dim: `D 에어샤워 ${WD}×${D}×${hB} · 정면 아크릴 + 포맥스` });
zone('구역', 'D 바닥 아래 빈 공간', WB, 0, -z0, WT, yB0, z0, '#e6d3b5', 0.1, { dim: `D 바닥 아래 ${WD}×${D}×${hC} · 막힌 빈 공간` });

/* ---------- 모듈 경계 (패킹 + 버클) ---------- */
var p;
p = '0 모듈 경계 (패킹 · 버클 · 손잡이)';
ring(p, '하단↔중단 패킹', WT / 2, yB1, 0, WT, D, 0.8, 0.3, C.gasket);
ring(p, '중단↔상단 패킹', WT / 2, yF1, 0, WT, D, 0.8, 0.3, C.gasket);
[[4, yB1], [WT - 4, yB1], [4, yF1], [WT - 4, yF1]].forEach((c, i) => {
  add(p, '버클 앞 ' + (i + 1), 'box', c[0], c[1], z0 + 0.4, 1.6, 1.4, 0.6, '#212529');
  add(p, '버클 뒤 ' + (i + 1), 'box', c[0], c[1], -z0 - 0.4, 1.6, 1.4, 0.6, '#212529');
});
add(p, '손잡이 왼쪽', 'box', -0.6, yB0 + 8, 4, 1, 1.2, 8, '#212529');   // 들 때는 급수병 기둥(11)을 먼저 빼고 잡음 (v4)
add(p, '손잡이 오른쪽', 'box', WT + 0.6, yB1 - 3, 1, 1, 1.2, 8, '#212529');

/* 1 외기 흡입구: 필터 카세트 2cm + 바깥으로 열리는 문 */
p = '1 외기 흡입구 (필터 카세트 · 바깥으로 열림 · 서보 D26)';
ring(p, '카세트 틀', xR(33), yA1 - 1, 0, 12, 12, 1, 2, C.wood);
add(p, '외기 필터 (부직포 약 1cm)', 'box', xR(33), yA1 - 1, 0, 10, 1, 10, '#e9d8a6', { dim: '외기 필터 카세트 12×12×2' });
flap(p, '외기 문 (바깥으로)', xR(27), yA1, 0, 12, 12, 30);
add(p, '문틀 턱 (안쪽)', 'box', xR(38.6), yA1 - 0.3, 0, 0.8, 0.6, 10, C.stop);
add(p, '서보', 'box', xR(33), yA1 + 1.2, -8.5, 3.2, 2.2, 1.6, C.servo);

/* 2 재순환 주름관 (v3.7): 안지름 7 · 바깥지름 약 8 (추정) · 순환 팬 없음 — P12 Pro 2개가 만든 압력 차로 돎
   아래: C 왼쪽 벽 Ø7 구멍에 바깥에서 맞댐 (안으로 밀어 넣지 않음 · 판 두께 · 문틀 턱을 빼면 C 안쪽 여유가 약 7cm)
   위: 프리필터(3) 서랍 위 ~ 천장 틈 3cm로 들어가야 해서 둥근 관 대신 납작 구멍 14×2.8 (39.2cm² ≈ Ø7의 38.5cm²) + 바깥 변환 상자
   x -6: 벽과 관 사이 2cm · z -5: 급수병 기둥(11 · z 1 ~ 10)과 2cm 띄움 */
p = '2 재순환 주름관 안지름 7 (바깥 약 8 · 순환 팬 없음)';
const dIn = 7, dOut = 8, dX = -6, dZc = -5, dYb = hC / 2;
const slotW = 14, slotH = 2.8, slotY = yA1 - 1.5, slotZ = -2.7;
const boxY0 = yA1 - 3.1, ductLen = boxY0 - dYb;
add(p, '맞댐 테두리 (아래 · 벽 바깥)', 'cyl', -0.25, dYb, dZc, 10, 0.5, 10, C.wood, { rz: 90, op: 0.8, dim: '맞댐 테두리 Ø10 · 벽 구멍 Ø7' });
add(p, '벽 구멍 Ø7 (아래)', 'cyl', 0, dYb, dZc, dIn, 0.1, dIn, '#343a40', { rz: 90 });
add(p, '관 아래', 'cyl', (dX - 0.5) / 2, dYb, dZc, dOut, -dX - 0.5, dOut, C.air, { rz: 90, op: 0.55 });
add(p, '관 세로', 'cyl', dX, (dYb + boxY0) / 2, dZc, dOut, ductLen, dOut, C.air, { op: 0.55, dim: `주름관 안지름 7 × 약 ${Math.round(ductLen - dX)}` });
add(p, '벽 구멍 14×2.8 (위)', 'box', 0, slotY, slotZ, 0.1, slotH, slotW, '#343a40', { dim: '납작 구멍 14×2.8 (프리필터 위)' });
add(p, '변환 상자 (둥근 관 → 납작 구멍)', 'box', -5.1, yA1 - 1.5, -4.3, 10.2, 3.2, 11, C.wood, { op: 0.6, dim: '변환 상자 약 10×15×3 · 우드락' });
add(p, '변환 상자 앞쪽 날개 (급수병 앞에서 얇게)', 'box', -1.2, yA1 - 1.5, 3, 2.4, 3.2, 3.6, C.wood, { op: 0.6 });

/* 3 프리필터 서랍 (틀 2cm + 부직포 1cm) */
p = '3 프리필터 서랍 (틀 2 · 부직포 1)';
ring(p, '서랍 틀', WT / 2, yA1 - 4, 0, WT - 1, D - 1, 1, 2, C.wood);
add(p, '프리필터 부직포', 'box', WT / 2, yA1 - 4, 0, WT - 3, 1, D - 3, '#f3e9c6', { dim: `프리필터 서랍 ${WT - 1}×${D - 1}×2` });
add(p, '손잡이', 'box', WT / 2, yA1 - 4, z0 + 0.5, 6, 0.8, 1, C.servo);

/* 4 · 7 펠티어 키트 JK-A-CH1 (오른쪽 벽) — 치수는 판매자 그림, 실물 실측 전
   벽: 3D는 두께 0이지만 키트 자리는 우드락 5T 2겹(x WT ~ WT+1) + 패드 0.1을 넣어 계산 (💡 · v3.8은 아크릴 5T 0.5)
   side +1: 큰 방열판이 밖(제습) · side -1: 큰 방열판이 안(재가열, 뒤집어 설치)
   작은 방열판의 65mm 변과 큰 방열판의 100mm 변을 앞뒤(z)로 → 작은 방열판 핀이 세로라 물이 아래로 흐름 */
const WALL_T = 1.0, PAD = 0.1, TEC_T = 0.4;
/* v4.1 (박지원 12/22 21:08): v4의 벽 구멍 7×7은 스펀지(약 7.2×7.7 · 사진 비율 추정)보다 작아서 안 들어감 → 스펀지 + 사방 1mm */
const SP_Y = 7.2, SP_Z = 7.7, HOLE_Y = SP_Y + 0.2, HOLE_Z = SP_Z + 0.2;
function kitJK(g, yc, side, coldName, hotName) {
  const face = side > 0 ? WT + WALL_T : WT;                       // 큰 방열판 쪽 벽면
  const at = (d, t) => face + side * (PAD + d + t / 2);           // 큰 방열판 쪽으로 d ~ d+t
  const back = (d, t) => face + side * (PAD - d - t / 2);         // 작은 방열판 쪽으로 d ~ d+t
  add(g, '벽 구멍 7.4×7.9 (실물 실측 뒤 뚫기)', 'box', WT + WALL_T / 2, yc, 0, WALL_T, HOLE_Y, HOLE_Z, '#343a40', { op: 0.18, dim: '벽 구멍 약 7.4×7.9 = 스펀지 + 사방 1mm (스펀지 7.2×7.7은 사진 비율 추정 · 실물을 재고 뚫기)' });
  add(g, '펠티어 소자 TEC1-12706', 'box', back(0, TEC_T), yc, 0, TEC_T, 4, 4, '#222');
  add(g, '키트 단열 스펀지 (포함)', 'box', back(0, TEC_T), yc, 0, TEC_T, SP_Y, SP_Z, '#fff3bf', { op: 0.6, dim: '스펀지 바깥 약 7.2×7.7 (사진 비율 추정 · 가운데 4×4 뚫림)' });
  add(g, '큰 방열판 바닥 (' + hotName + ')', 'box', at(0, 0.5), yc, 0, 0.5, 9.5, 10, C.hot, { dim: '큰 방열판 10×9.5×2.5 (판매자 그림)' });
  add(g, '큰 방열판 핀 (' + hotName + ')', 'box', at(0.5, 2.0), yc, 0, 2.0, 9.5, 10, C.hot, { op: 0.8 });
  add(g, '큰 팬 90×90×25 (12V 2선)', 'box', at(2.5, 2.5), yc, 0, 2.5, 9, 9, '#495057', { op: 0.85, dim: '큰 팬 9×9×2.5 · 12V 2선' });
  add(g, '작은 방열판 바닥 (' + coldName + ')', 'box', back(TEC_T, 0.4), yc, 0, 0.4, 4.5, 6.5, C.cold, { dim: '작은 방열판 4.5×6.5×3 · 양 끝 탭에 볼트 (판매자 그림)' });
  for (let i = 0; i < 9; i++) add(g, '작은 방열판 핀 ' + (i + 1), 'box', back(TEC_T + 0.4, 2.6), yc, -2.0 + i * 0.5, 2.6, 4.5, 0.1, C.cold);
  add(g, '작은 팬 40×40×10 (12V 2선)', 'box', back(TEC_T + 3.0, 1.0), yc, 0, 1.0, 4, 4, '#495057', { op: 0.85, dim: '작은 팬 4×4×1 · 12V 2선' });
  [[-1, '아래'], [1, '위']].forEach(([s, w]) => {
    const y0 = yc + s * 4.75;
    add(g, 'ㄴ자 앵글 ' + w + ' (벽에 볼트 + 넓은 와셔)', 'box', face + side * 0.075, y0 + s * 1.0, 0, 0.15, 2.0, 10, C.alu, w === '아래' ? { dim: '알루미늄 ㄴ자 앵글 약 2×2×10 (제안)' } : {});
    add(g, 'ㄴ자 앵글 ' + w + ' (방열판 받침)', 'box', face + side * 1.075, y0 + s * 0.075, 0, 1.85, 0.15, 10, C.alu);
  });
}
p = '4 제습 키트 JK-A-CH1 (작은 방열판 = 차가운 면 안 · 핀 세로)';
const yk4 = yA(68);
kitJK(p, yk4, 1, '차가움 · 안', '뜨거움 · 밖');

/* 4-1 제습 통로 (아크릴 2T · 바람 일부만 천천히 통과) */
p = '4-1 제습 통로 (아크릴 2T · 공기 일부만 천천히)';
zone(p, '제습 통로', xR(33.5), yA(64.9), -5, xR(39.9), yA(73.5), 5, '#d0ebff', 0.35, { dim: '제습 통로 6.4×10×8.6 · 아크릴 2T' });
add(p, '입구 조절판 (수동)', 'box', xR(35), yA(73.65), 0, 3, 0.3, 10, '#868e96', { dim: '입구 조절판 (밀어서 크기 조절)' });
/* 4-3 통로 입구 칼라 (스펀지) · 프리필터 서랍과 통로 사이 간격 막기 */
p = '4-3 통로 입구 칼라 (스펀지 · 서랍을 뺄 때 걸리지 않게 1.7cm 띄움)';
add(p, '칼라 앞', 'box', xR(36.7), yA(74.5), 4.85, 6.4, 2.0, 0.3, '#fff3bf', { op: 0.85, dim: '입구 칼라 6.4×10×2 (스펀지)' });
add(p, '칼라 뒤', 'box', xR(36.7), yA(74.5), -4.85, 6.4, 2.0, 0.3, '#fff3bf', { op: 0.85 });
add(p, '칼라 왼쪽', 'box', xR(33.65), yA(74.5), 0, 0.3, 2.0, 10, '#fff3bf', { op: 0.85 });
add(p, '칼라 오른쪽', 'box', xR(39.75), yA(74.5), 0, 0.3, 2.0, 10, '#fff3bf', { op: 0.85 });

/* 5 막이판 서랍 (5° · 앞쪽 배수) — 깊이 26 → 20이라 서랍 길이도 줄임 */
p = '5 막이판 서랍 (5° · 제습 통로 바닥 · 앞쪽으로 배수)';
const dz0 = -z0 + 3.5, dz1 = z0 - 1, dL = dz1 - dz0, dzc = (dz0 + dz1) / 2, dyc = yA(62.5);
const yAt = z => dyc - T5 * (z - dzc);
add(p, '물받이 판', 'box', xR(32.8), dyc, dzc, 13.6, 0.4, dL, '#ced4da', { rx: 5, dim: `서랍 13.6×${f(dL)} · 5°` });
add(p, '옆 턱 (왼쪽)', 'box', xR(26.2), dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '옆 턱 (오른쪽)', 'box', xR(39.4), dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '뒤 턱', 'box', xR(32.8), yAt(dz0) + 0.8, dz0, 13.6, 1.2, 0.4, '#ced4da');
add(p, '막이판 (물방울 차단)', 'box', xR(27), dyc + 3, dzc, 0.4, 5, dL - 1, '#adb5bd', { rx: 5 });
add(p, '앞판 + 손잡이', 'box', xR(32.8), yAt(dz1) + 0.4, z0 + 0.25, 14.6, 3.5, 0.5, '#ced4da');
add(p, '배수 니플', 'cyl', xR(38.2), yAt(dz1) - 0.3, z0 + 1.2, 0.8, 2, 0.8, C.water, { rx: 90 });
p = '5-1 서랍 레일 · 기둥';
add(p, '레일 (오른쪽 벽)', 'box', xR(39.7), dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
add(p, '레일 (왼쪽)', 'box', xR(26.6), dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
[-z0 + 5, z0 - 2.5].forEach((z, i) => {
  const top = yAt(z) - 0.7;
  add(p, '받침 기둥 ' + (i + 1), 'box', xR(26.6), (yF1 + top) / 2, z, 0.8, top - yF1, 0.8, C.rail, i === 0 ? { dim: '기둥 0.8×0.8' } : {});
});

/* 6 응결수 병 (상자 밖 오른쪽) */
p = '6 응결수 병 500ml + 호스';
const nz = z0 + 2.2, ny = yAt(dz1) - 0.3, bX = WT + 7, bZ = z0 - 2;
path(p, '배수 호스', [[xR(38.2), ny, nz], [bX, ny, nz], [bX, 21, nz], [bX, 21, bZ]], 0.6, C.water);
add(p, '생수병 500ml', 'cyl', bX, 8, bZ, 6.5, 20, 6.5, C.bottle, { op: 0.75, dim: '500ml 병 Ø6.5×21' });
add(p, '뚜껑', 'cyl', bX, 18.6, bZ, 3, 1.2, 3, '#4dabf7');

/* 7 재가열 키트 JK-A-CH1 (뒤집어 설치: 큰 방열판이 안) */
p = '7 재가열 키트 JK-A-CH1 (뒤집어 설치 · 큰 방열판 = 뜨거운 면 안)';
const yk7 = yA(53);
kitJK(p, yk7, -1, '차가움 · 밖', '뜨거움 · 안');

/* 9 가습실 — 깊이 22 → 18 (상자 깊이 20 안에 앞뒤 1cm 여유) */
p = '9 가습실 (기화식 · 아크릴 2T · 아래에서 우드락 다리로 받침)';
const hx0 = 0.5, hx1 = 14, hy0 = yA(57), hy1 = yA(69), hz = z0 - 1;
zone(p, '가습실 벽', hx0, hy0, -hz, hx1, hy1, hz, '#a8dcc6', 0.3, { dim: `가습실 13.5×${2 * hz}×12` });
add(p, '트레이', 'box', 7.9, hy0 + 1.1, 0, 10.2, 2.2, 11, '#a8dcc6', { dim: '트레이 10.2×11 · 심지 폭 10 (팬 8cm에 맞춤)' });
[3.6, 5.8, 8].forEach((x, i) => add(p, '심지 ' + (i + 1), 'box', x, hy0 + 4.2, 0, 0.5, 5, 10, C.water));
/* v4: 벽에 거는 ㄴ 받침 → 팬 판 윗면(y 35.5)에 세우는 우드락 2겹 다리판 2장 + 가로대
   z ±8: 팬 프레임(z ±6)에서 1.5 비키고 경계 패킹(z ±9.2 ~)과도 안 겹침 · x 1 ~ 11: 오른쪽 모서리로 나오는 팬 선(x 11.5 · 12.5)을 막지 않음 */
const legY0 = yD1 + 0.5, legH = hy0 - legY0;
[[-8, '뒤'], [8, '앞']].forEach(([z, w], i) => add(p, `다리판 ${w} (우드락 5T 2겹)`, 'box', 6, legY0 + legH / 2, z, 10, legH, 1, C.wood, i === 1 ? { dim: `다리판 10×${f(legH)} · 5T 2겹 (제안)` } : {}));
add(p, '다리 가로대 (흔들림 막이 · 우드락 5T 2겹)', 'box', 1.5, hy0 - 2.5, 0, 1, 5, 15, C.wood, { dim: '가로대 15×5 · 5T 2겹' });
/* 8 가습실 문: 바깥으로 열림 · 문틀 턱은 안쪽 */
p = '8 가습실 문 (위쪽 경첩 · 바깥으로 열림 · 공기 유도판 · 서보 D30)';
const dHinge = [14.5, yA(67.0)], dOpen = 40, dLen = 10, dr = dOpen * Math.PI / 180;
add(p, '문판 (열림 40°)', 'box', dHinge[0] + (dLen / 2) * Math.sin(dr), dHinge[1] - (dLen / 2) * Math.cos(dr), 0, 0.5, dLen, 12, C.door, { rz: dOpen, dim: '문 12×10 · 위쪽 경첩 · 열림 40°' });
add(p, '문틀 턱 (위 · 안쪽)', 'box', 13.7, yA(66.3), 0, 0.4, 0.6, 10.6, C.stop);
add(p, '문틀 턱 (아래 · 안쪽)', 'box', 13.7, yA(57.7), 0, 0.4, 0.6, 10.6, C.stop);
[-5.3, 5.3].forEach((z, i) => add(p, '문틀 턱 (옆 ' + (i + 1) + ' · 안쪽)', 'box', 13.7, yA(62), z, 0.4, 8, 0.6, C.stop));
add(p, '서보 (경첩 축)', 'box', 14.9, yA(68.2), -7.2, 2.2, 2.2, 3.2, C.servo);
p = '10 가습실 12V 팬 (80×80×20 · 0.2A · 2선)';
add(p, '12V 팬 80×80×20', 'box', 1.5, yA(61.5), 0, 2, 8, 8, '#1f5fb0', { dim: '12V 팬 80×80×20 · 0.2A · 2선 (빨강 + · 검정 −)' });
add(p, '날개', 'cyl', 1.5, yA(61.5), 0, 7.2, 2.1, 7.2, '#5fa0e8', { rz: 90 });

/* 11 급수병 (상자 밖 왼쪽) — v4: 벽 선반 받침 → 책상부터 올라오는 9×9 우드락 네모 기둥 (무게는 책상이 받고 벽에는 넘어짐만 막음) */
p = '11 급수병 500ml (거꾸로 · 수위 자동 유지 · 책상부터 우드락 기둥)';
const bx = -6, bz = z0 - 4.5;
add(p, '선반 (기둥 윗판)', 'box', bx, yA(56.2), bz, 9, 0.6, 9, C.wood, { dim: '윗판 9×9' });
const pcT = yA(56.2) - 0.3, pcH = pcT + 2;                                      // 책상 y -2 ~ 윗판 아래
[[-1, '왼쪽'], [1, '오른쪽']].forEach(([s, w]) => add(p, `기둥 판 ${w}`, 'box', bx + s * 4.25, pcT - pcH / 2, bz, 0.5, pcH, 8, C.wood, { op: 0.9 }));
[[1, '앞'], [-1, '뒤']].forEach(([s, w]) => add(p, `기둥 판 ${w}`, 'box', bx, pcT - pcH / 2, bz + s * 4.25, 9, pcH, 0.5, C.wood, s === 1 ? { op: 0.9, dim: `우드락 기둥 9×9 · 높이 ${f(pcH)} (속 빔 · 제안)` } : { op: 0.9 }));
add(p, '벽 고정 (넘어짐 막이만 · 찍찍이)', 'box', -0.8, yA(52), bz, 1.4, 2, 4, C.rail);
add(p, '급수 컵', 'cyl', bx, yA(58), bz, 7, 3, 7, '#e9ecef', { op: 0.85 });
add(p, '병 목', 'cyl', bx, yA(59.5), bz, 2.8, 3, 2.8, C.bottle, { op: 0.8 });
add(p, '생수병 500ml (거꾸로)', 'cyl', bx, yA(70), bz, 6.5, 18, 6.5, C.bottle, { op: 0.75, dim: '500ml 병 Ø6.5×21' });
add(p, '병 고정 링', 'cyl', bx, yA(72), bz, 7.4, 1.2, 7.4, C.rail, { op: 0.8 });
add(p, '고정 링 팔', 'box', -1.4, yA(72), bz, 2.6, 0.8, 1, C.rail);
path(p, '급수 호스', [[-2.6, yA(58.1), bz], [2.0, yA(58.1), bz], [2.0, yA(58.1), 5], [2.9, yA(58.1), 5]], 0.6, C.water);

/* 12 팬 판 · 14 HEPA (틀 사이에 끼우는 2cm 층)
   팬 2개 프레임 합 = 24 = B 가로 24 (박지원 12/21 확정): 팬 프레임 가장자리를 틀(팬 판 · 우드락)에 얹어 고정하는 구조라 24 그대로 */
p = '12 팬 판 · P12 Pro ×2';
add(p, '팬 판 (포맥스 5T)', 'box', WB / 2, yD1 + 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#d5d9de', { dim: `팬 판 ${f(WB - 0.4)}×${f(D - 0.4)}` });
[WB / 2 - 6, WB / 2 + 6].forEach((x, i) => {
  add(p, 'P12 Pro ' + (i + 1), 'box', x, yD1 + hFan / 2, 0, 12, hFan, 12, '#1f5fb0', i === 0 ? { dim: 'P12 Pro 12×12×2.5 · 두 개가 가로 24 · 프레임 가장자리를 틀에 얹어 고정' } : {});
  add(p, '날개 ' + (i + 1), 'cyl', x, yD1 + hFan / 2, 0, 11, hFan + 0.1, 11, '#5fa0e8');
});
p = '14 HEPA (H12 표기 · 원단 1cm · 위아래 틀로 고정)';
ring(p, '아래 틀', WB / 2, yB1 + 0.25, 0, WB, D, 1, 0.5, C.wood);
add(p, 'HEPA 시트', 'box', WB / 2, yB1 + 1, 0, WB - 1, 1, D - 1, '#9b7fd4', { dim: `HEPA 층 ${WB}×${D}×2 (원단 1)` });
ring(p, '위 틀 + 패킹', WB / 2, yH1 - 0.25, 0, WB, D, 1, 0.5, C.wood);

/* 15 안쪽 자동문: 청정 구역 쪽으로 열림 · 문틀 턱은 에어샤워실 쪽
   v3.6: 높이 16 → 14 (B 높이 20 · 위 서보 자리) · 경첩 z -5 → -4.5 (RFID 자리 확보) · v4에서 장비를 뺐지만 문 자리는 그대로 */
p = '15 안쪽 자동문 (청정 구역 쪽으로 · 서보 D28)';
const dH = 14, dW = 10, dZ = -4.5, dY = yB0 + dH / 2;
wallDoor(p, '문', WB, dY, dZ, dW, dH, -1, 25, { dim: `문 ${dW}×${dH}` });
doorLip(p, WB, +1, dZ, dW, yB0, dH);
add(p, '서보', 'box', WB - 1.2, yB0 + dH + 1.5, dZ + 1, 1.6, 2.2, 3.2, C.servo);

/* 16 B 바닥판 + 리턴 플랩 ×3 (v4 · 가운데에서 3mm 치우친 축 · 밀리는 쪽(C)에 스토퍼)
   닫힘: B 기압이 넓은 쪽(왼쪽)을 아래 스토퍼로 누름 · 열림: 넓은 쪽은 B로 올라오고 좁은 쪽은 C로 내려감 → 바람 힘이 서로 거의 지워짐
   바닥판 5T(y 7.5 ~ 8) 아래에 문틀을 매달아 축을 y 6.8에 둠 → SG90(두께 1.2)이 바닥 밑에 다 들어가 바닥에 홈을 안 팜
   구멍 자리: 장비를 빼서 빈 바닥에 앞 2개 · 뒤 1개 → 바닥 어디서든 가장 가까운 구멍까지 11.2 안 (v3.8은 14.2)
   · 안쪽 자동문(15)이 도는 반지름 10 밖 · PM-G7 받침대(12, z 1)와 재순환 관 입구(C 왼벽 뒤쪽)를 피함
   3D에는 닫힘 · 반 열림 · 열림을 하나씩 보여 줌 (실제로는 3개가 같은 부품) */
p = '16 B 바닥 + 리턴 플랩 ×3 (치우친 축 · 아래 스토퍼 · 서보 D27 · D38 · D39)';
const FL = { w: 6, d: 5, off: 0.3, gap: 0.1, t: 0.5, at: [[1.5, 4], [12, 4], [7.5, -6]], yAx: 6.8, wall: 0.5, lip: 0.4, deg: [0, 45, 70] };   // at = 구멍 왼쪽 · 뒤쪽 모서리 (x, z)
const yU = yB0 - 0.5;                                                          // yU = 바닥판 아랫면
const slab = (name, x0, x1, za, zb, extra) => add(p, name, 'box', (x0 + x1) / 2, yB0 - 0.25, (za + zb) / 2, x1 - x0, 0.5, zb - za, '#e9e4d6', Object.assign({ op: 0.75 }, extra || {}));
{
  // 바닥판은 한 장이에요. 구멍 3개를 그리려고 3D에서만 조각으로 나눔
  const [[xa, zf], [xb], [xc, zb]] = FL.at, w = FL.w, d = FL.d;
  slab('B 바닥판 1 (한 장 · 조각은 그림용)', 0, WB, -z0, zb, { dim: `B 바닥 ${WB}×${D} · 5T · 구멍 ${w}×${d} ×3` });
  slab('B 바닥판 2', 0, xc, zb, zb + d);
  slab('B 바닥판 3', xc + w, WB, zb, zb + d);
  slab('B 바닥판 4', 0, WB, zb + d, zf);
  slab('B 바닥판 5', 0, xa, zf, zf + d);
  slab('B 바닥판 6', xa + w, xb, zf, zf + d);
  slab('B 바닥판 7', xb + w, WB, zf, zf + d);
  slab('B 바닥판 8', 0, WB, zf + d, z0);
}
FL.at.forEach(([hx, hz], i) => {
  const k = i + 1, ax = hx + FL.w / 2 + FL.off, t = FL.deg[i] * Math.PI / 180;
  const hz1 = hz + FL.d, fzc = hz + FL.d / 2;
  const yF = (yU + 6.3) / 2, hF = yU - 6.3;                                   // 문틀 y 6.3 ~ 7.5
  add(p, `문틀 ${k} 왼쪽`, 'box', hx - FL.wall / 2, yF, fzc, FL.wall, hF, FL.d, C.wood);
  add(p, `문틀 ${k} 오른쪽`, 'box', hx + FL.w + FL.wall / 2, yF, fzc, FL.wall, hF, FL.d, C.wood);
  add(p, `문틀 ${k} 앞 (축 구멍)`, 'box', hx + FL.w / 2, yF, hz1 + FL.wall / 2, FL.w + 1, hF, FL.wall, C.wood);
  add(p, `문틀 ${k} 뒤 (축 구멍)`, 'box', hx + FL.w / 2, yF, hz - FL.wall / 2, FL.w + 1, hF, FL.wall, C.wood);
  // 스토퍼: 넓은 쪽(왼쪽) 아래 · C 쪽 · ㄷ자 · 구멍 안으로 0.4 나옴 · 위에 스펀지 약 3mm(눌려서 0.25)
  const sW = FL.wall + FL.lip, sx0 = hx + FL.lip, sx1 = ax - 0.5;
  add(p, `스토퍼 ${k} 끝`, 'box', hx - FL.wall + sW / 2, 6.05, fzc, sW, 0.5, FL.d + 1, C.stop, i === 0 ? { dim: '스토퍼 (넓은 쪽 아래 · C 쪽)' } : {});
  add(p, `스토퍼 ${k} 앞`, 'box', (sx0 + sx1) / 2, 6.05, hz1 + FL.wall - sW / 2, sx1 - sx0, 0.5, sW, C.stop);
  add(p, `스토퍼 ${k} 뒤`, 'box', (sx0 + sx1) / 2, 6.05, hz - FL.wall + sW / 2, sx1 - sx0, 0.5, sW, C.stop);
  add(p, `스펀지 ${k} 끝`, 'box', hx + FL.lip / 2, 6.425, fzc, FL.lip, 0.25, FL.d, '#ffd43b');
  add(p, `스펀지 ${k} 앞`, 'box', (sx0 + sx1) / 2, 6.425, hz1 - FL.lip / 2, sx1 - sx0, 0.25, FL.lip, '#ffd43b');
  add(p, `스펀지 ${k} 뒤`, 'box', (sx0 + sx1) / 2, 6.425, hz + FL.lip / 2, sx1 - sx0, 0.25, FL.lip, '#ffd43b');
  // 플랩: 구멍보다 사방 1mm 작게 · 축에서 넓은 쪽 3.2 · 좁은 쪽 2.6 · 열리면 왼쪽이 위로
  add(p, `플랩 ${k} (${['닫힘', '반 열림 45°', '열림 70°'][i]})`, 'box', ax - FL.off * Math.cos(t), FL.yAx + FL.off * Math.sin(t), fzc, FL.w - 2 * FL.gap, FL.t, FL.d - 2 * FL.gap, C.door,
    { rz: -FL.deg[i], dim: `플랩 ${f(FL.w - 0.2)}×${f(FL.d - 0.2)} · ${['닫힘', '반 열림', '열림'][i]}` });
  add(p, `축 ${k} (꼬치 Ø3mm · 가운데에서 3mm)`, 'cyl', ax, FL.yAx, (hz - 0.7 + hz1 + 0.5) / 2, 0.3, FL.d + 1.2, 0.3, '#212529', { rx: 90 });
  // SG90: 약 22.2×11.8×31mm · 축이 앞(z+)을 보게 눕혀 바닥 밑면에 붙임
  add(p, `서보 ${k} SG90 (바닥 밑)`, 'box', ax + 0.5, FL.yAx, hz - 2.25, 2.2, 1.2, 2.5, C.servo, i === 0 ? { dim: 'SG90 (바닥 밑 · 축과 일직선)' } : {});
  add(p, `서보 ${k} 귀`, 'box', ax + 0.5, FL.yAx, hz - 1.7, 3.2, 1.2, 0.25, C.servo);
  add(p, `서보 ${k} 혼`, 'cyl', ax, FL.yAx, hz - 0.8, 0.7, 0.4, 0.7, '#f8f9fa', { rx: 90 });
});

/* 17 바깥문: 에어샤워실 쪽으로 열림 · 문틀 턱은 바깥 */
p = '17 바깥문 (에어샤워실 쪽으로 · 서보 D29)';
wallDoor(p, '문', WT, dY, dZ, dW, dH, -1, 25, { dim: `문 ${dW}×${dH}` });
doorLip(p, WT, +1, dZ, dW, yB0, dH);
add(p, '서보', 'box', WT - 1.2, yB0 + dH + 1.5, dZ + 1, 1.6, 2.2, 3.2, C.servo);
add('18 RFID (바깥문 옆)', 'RFID RC522', 'box', WT + 0.45, yB0 + 8, z0 - 2, 0.4, 6, 4, C.pm, { badge: 'RFID', dim: 'RFID 6×4' });
/* 18-2 퇴실용 RFID (v4 💡): 모형 안에는 손이 못 들어가니 "청정 구역 안쪽 리더"를 정면 바깥면에 빼 둠
   안쪽 자동문(x 24) 바로 왼쪽 아래 · C 높이(y 0 ~ 8)라 B 정면을 가리지 않음 · 1개 더 사기 전에는 18번 하나로 나가기도 함 */
add('18-2 RFID 퇴실용 (정면 바깥면 · 안쪽 문 옆 · 1개 구매 필요)', 'RFID RC522 #2', 'box', WB - 3.5, 4, z0 + 0.35, 6, 4, 0.4, C.pm, { badge: 'RFID 나가기', dim: 'RFID 6×4' });
/* 26 문 안내 LED (v4 💡): 미니어처 조명이던 RGB LED #2 · #3을 문 위로 옮김 · 에어샤워실로 "들어가려는" 사람이 보는 쪽에 붙임 */
p = '26 문 안내 LED (RGB #2 안쪽 문 위 · #3 바깥문 위)';
add(p, 'RGB LED #2 (안쪽 문 위 · B 쪽)', 'box', WB - 0.25, yB0 + dH + 1.6, dZ + dW / 2, 0.5, 1.5, 2, '#51cf66', { badge: 'LED 안쪽 문', dim: 'RGB LED 약 2×1.5 (확인 필요) · D47 · D48 · D49' });
add(p, 'RGB LED #3 (바깥문 위 · 바깥쪽)', 'box', WT + 0.25, yB0 + dH + 1.6, dZ + dW / 2, 0.5, 1.5, 2, '#f03e3e', { badge: 'LED 바깥문', dim: 'RGB LED 약 2×1.5 (확인 필요) · D31 · D32 · D33' });

/* 19 에어샤워 바닥 + 배기 그릴 (v4.1): 격자는 칸이 3cm 넘게 비어 사람이 디딜 수 없었음 (박지원 12/22) → 청정 구역 바닥과 같은 높이의 막힌 판
   실제 에어샤워처럼 바람은 벽 노즐에서 나와 벽 아래 그릴로 나감 · 바닥 밑 배기구는 없앰
   그릴 자리: 바깥문 양옆 벽 아래 · 앞쪽은 RFID(18, y 13부터) 아래까지만 · 합 45.6cm² (꼬치 살을 빼면 약 40) = 노즐 합 19.6cm²의 2배 */
p = '19 에어샤워실 평평한 바닥 + 벽 아래 배기 그릴 2개 (부직포)';
const xs = WB + WD / 2;
add(p, '바닥판 (B 바닥과 같은 높이)', 'box', xs, yB0 - 0.25, 0, WD - 0.4, 0.5, D - 0.4, '#ced4da', { dim: `평평한 바닥 ${f(WD - 0.4)}×${f(D - 0.4)}` });
add(p, '바닥 받침 왼쪽', 'box', WB + 0.7, yB0 - 1, 0, 1, 1, D - 0.4, '#adb5bd');
add(p, '바닥 받침 오른쪽', 'box', WT - 0.7, yB0 - 1, 0, 1, 1, D - 0.4, '#adb5bd');
add(p, '바닥 받침 가운데', 'box', xs, yB0 / 2 - 0.25, 0, 1, yB0 - 0.5, D - 0.4, '#adb5bd', { dim: '가운데 받침판 (처짐 막기)' });
[['뒤', -z0 + 0.6, 4, 8, 2], ['앞', 6, 3.4, 4, 1]].forEach(([n, gz, gw, gh, bars]) => {
  add(p, `배기 그릴 ${n} ${f(gw)}×${f(gh)}`, 'box', WT, yB0 + 0.4 + gh / 2, gz + gw / 2, 0.2, gh, gw, '#495057', { dim: `배기 그릴 ${f(gw)}×${f(gh)}`, ...(n === '뒤' ? { badge: '배기 그릴' } : {}) });
  add(p, `그릴 부직포 ${n}`, 'box', WT + 0.2, yB0 + 0.4 + gh / 2, gz + gw / 2, 0.2, gh + 0.6, gw + 0.6, '#e9d8a6', { op: 0.7 });
  for (let i = 1; i <= bars; i++) add(p, `그릴 살 ${n} ${i} (꼬치 Ø3mm)`, 'cyl', WT - 0.2, yB0 + 0.4 + gh / 2, gz + i * gw / (bars + 1), 0.3, gh, 0.3, '#f8f9fa');
});

/* 서는 자리: 바깥문은 안으로 10 들어와 x 28까지 지나감 → 사람(모형)은 안쪽 문 쪽 x 24.3 ~ 27.9에 섬 · 초음파(S10)도 이 줄을 봄
   v4.1: 팬이 밖으로 나가 뒤로 2.5 넓어짐 → 안쪽 문 한가운데(z 0.5)로 맞춤 · 노즐 왼쪽 두 줄이 바로 이 자리로 붊 */
add(p, '서는 자리 표시', 'box', WB + 2.1, yB0 + 0.05, dZ + dW / 2, 3.6, 0.1, 6.6, '#ffd43b', { op: 0.8, dim: '서는 자리 3.6×6.6 · 바깥문이 안 닿는 곳' });

/* 20 에어샤워 팬 상자 (v4.1 · 박지원 12/22 "팬을 바깥으로 빼서 추가 공간을 설계해")
   바깥 → 안쪽: 갈아 끼우는 필터 틀 3 · 틈 1 · 꼬치 2개(팬이 뒤로 안 빠짐) · P12 Pro 2.5 · 빈 공간 3 · 뒷벽 구멍 25개 = 모두 9.5
   필터: 남는 HEPA, 없으면 마스크 필터 (박지원 12/22) · 저항이 커서 평평하게 대지 않고 깊이 2.5로 8번 접어 넓이를 약 3배(약 510cm²)로 💡
   이 방은 사람이 들어가는 방이 아니라 반도체 공정의 순서와 로직을 보여 주는 모형 (박지원 12/22)
   상자 = 우드락 5T 네모 통 13.2×13.2×6.5 · 안에 폭 3 받침 띠 4개(팬이 앞으로 더 못 들어감 = 빈 공간 깊이) · 책상까지 다리판 2개
   가운데 높이 14.5: 위로 지나가는 센서 선(y 22)과 관통부 P-D를 피함 */
p = '20 에어샤워 팬 상자 (뒷벽 밖 · P12 Pro + 빈 공간 3) + 뒷벽 노즐 구멍 25개';
const FB = { y: 14.5, in: 12.2, w: 0.5, gap: 3, tail: 1, d: 6.5 }, fbo = FB.in + 2 * FB.w, fbz = -z0 - FB.d / 2, fzF = -z0 - FB.gap - 1.25;
for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) add(p, `노즐 구멍 ${i * 5 + j + 1}`, 'cyl', 25.9 + j * 1.8, 9.5 + i * 2.5, -z0, 1, 0.24, 1, '#212529', { rx: 90, ...(i === 4 && j === 4 ? { badge: '노즐 구멍 25개', dim: 'Ø1 × 25 (가로 간격 1.8 · 세로 2.5)' } : {}) });
add(p, '상자 위판', 'box', xs, FB.y + FB.in / 2 + FB.w / 2, fbz, fbo, FB.w, FB.d, '#f1f3f5', { op: 0.55, dim: `팬 상자 ${f(fbo)}×${f(fbo)}×${f(FB.d)}` });
add(p, '상자 아래판', 'box', xs, FB.y - FB.in / 2 - FB.w / 2, fbz, fbo, FB.w, FB.d, '#f1f3f5', { op: 0.55 });
add(p, '상자 왼판', 'box', xs - FB.in / 2 - FB.w / 2, FB.y, fbz, FB.w, FB.in, FB.d, '#f1f3f5', { op: 0.55 });
add(p, '상자 오른판', 'box', xs + FB.in / 2 + FB.w / 2, FB.y, fbz, FB.w, FB.in, FB.d, '#f1f3f5', { op: 0.55 });
[['위', 0, 1], ['아래', 0, -1], ['왼쪽', -1, 0], ['오른쪽', 1, 0]].forEach(([n, sx, sy]) => add(p, `받침 띠 ${n} (빈 공간 3)`, 'box',
  xs + sx * (FB.in / 2 - 0.25), FB.y + sy * (FB.in / 2 - 0.25), -z0 - FB.gap / 2, sx ? 0.5 : FB.in, sx ? FB.in - 1 : 0.5, FB.gap, '#ffe8cc', { op: 0.6 }));
add(p, 'P12 Pro', 'box', xs, FB.y, fzF, 12, 12, 2.5, '#1f5fb0', { op: 0.6, badge: '에어샤워 팬', dim: 'P12 Pro 12×12×2.5' });
add(p, '날개', 'cyl', xs, FB.y, fzF, 11, 2.6, 11, '#5fa0e8', { rx: 90, op: 0.6 });
[-3.5, 3.5].forEach((dy, i) => add(p, `꼬치 ${i + 1} (Ø3mm · 팬 고정)`, 'cyl', xs, FB.y + dy, fzF - 1.45, 0.3, fbo + 0.8, 0.3, '#212529', { rz: 90 }));
const zf = -z0 - FB.d - 1.5;
[['위', 0, 1], ['아래', 0, -1], ['왼쪽', -1, 0], ['오른쪽', 1, 0]].forEach(([n, sx, sy]) => add(p, `필터 틀 ${n}`, 'box',
  xs + sx * (FB.in + FB.w) / 2, FB.y + sy * (FB.in + FB.w) / 2, zf, sx ? FB.w : fbo, sx ? FB.in : FB.w, 3, '#ffd8a8', n === '위' ? { badge: '필터 (갈아 끼움)', dim: `필터 틀 ${f(fbo)}×${f(fbo)}×3` } : {}));
for (let i = 0; i < 16; i++) add(p, `필터 주름 ${i + 1}`, 'box', xs - FB.in / 2 + (i + 0.5) * FB.in / 16, FB.y, zf, 0.08, FB.in, 2.6, '#ffffff', { ry: (i % 2 ? 1 : -1) * Math.atan(FB.in / 16 / 2.5) * 180 / Math.PI });
[-1, 1].forEach((s, i) => add(p, `팬 상자 다리판 ${i ? '오른쪽' : '왼쪽'}`, 'box', xs + s * 5.6, (FB.y - fbo / 2 - 2) / 2, fbz, 1, FB.y - fbo / 2 + 2, FB.d, '#dee2e6', i ? {} : { dim: `다리판 높이 ${f(FB.y - fbo / 2 + 2)} · 우드락 2겹` }));
add(p, '팬 상자 다리 가로대', 'box', xs, 1, fbz, 10.2, 3, 1, '#dee2e6');

/* 21 바닥판 + 다리 (v3.7: 바늘구멍 16개 삭제 — 리턴 공기는 모두 주름관(2)으로 · 기압은 리턴 플랩(16)이 맞춤) */
p = '21 바닥판 (구멍 없음) + 받침 다리';
add(p, '바닥판', 'box', WB / 2, 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#adb5bd', { dim: `바닥판 ${f(WB - 0.4)}×${f(D - 0.4)}` });
[[1, -z0 + 1], [1, z0 - 1], [WT - 1, -z0 + 1], [WT - 1, z0 - 1]].forEach((c, i) => add(p, '다리 ' + (i + 1), 'box', c[0], -1, c[1], 2, 2, 2, C.servo, i === 0 ? { dim: '다리 높이 2' } : {}));

/* 22 카메라 */
p = '22 관제 카메라 OV5647 #1 (입구 · 청정 구역 관제 영상 · 감지 없음 · 12/16)';
const cam = new THREE.Vector3(1.6, yB1 - 2.5, -z0 + 1.6), target = new THREE.Vector3(WB, yB0 + 7, 2);
const dir = target.clone().sub(cam).normalize();
add(p, '카메라 보드', 'box', cam.x - 0.3, cam.y, cam.z, 0.4, 2.5, 2.4, C.cam, { badge: '카메라' });
const L = 20, rad = Math.tan(27 * Math.PI / 180) * L;
const cc = cam.clone().add(dir.clone().multiplyScalar(L / 2));
const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().negate());
const eu = new THREE.Euler().setFromQuaternion(q, 'XYZ');
add(p, '촬영 범위 (약 54°)', 'cone', cc.x, cc.y, cc.z, rad * 2, L, rad * 2, '#ffd43b', { op: 0.12, rx: eu.x * 180 / Math.PI, ry: eu.y * 180 / Math.PI, rz: eu.z * 180 / Math.PI });

/* 23 제어부 · 24 케이블 관통부 */
// v4 (12/22 박지원: "파이랑 아두이노 멀티탭도 배치는 해. 선은 그리지 말고"): 빈 구역이던 제어부에 보드를 실제 크기로 넣음 · 3D에는 선을 그리지 않음
// 12×12×8로는 MB-102(16.5)부터 안 들어가서 20×12×11 · 2층으로 넓힘 💡 · 왼쪽 앞 모서리는 그대로라 선 길이 계산(harness)도 그대로
// 보드 크기: 메가 101.52×53.3 · 파이 4 85×56 · MB-102 165×55 · AOD4184 35×16×14mm (판매 규격) · 만능기판 9×7은 가정 (실측 전)
p = '23 제어부 2층 (상자 밖 오른쪽 뒤 · 물과 떨어뜨림)';
const cX = WT + 6, cZ = -z0 - 11;                       // 왼쪽 · 뒤쪽 모서리 (44, -21)
const PCB = '#1b7f5c';
zone(p, '제어부 20×12×11', cX, -2, cZ, cX + 20, 9, cZ + 12, '#999999', 0.14, { dim: '제어부 20×12×11 · 2층 (제안)' });
add(p, '아래층 판', 'box', cX + 10, -1.85, cZ + 6, 20, 0.3, 12, '#d5d9de');
add(p, '위층 판', 'box', cX + 10, 3.55, cZ + 6, 20, 0.3, 12, '#d5d9de', { op: 0.7 });
[[0.3, 0.3], [19.7, 0.3], [0.3, 11.7], [19.7, 11.7]].forEach((c, i) => add(p, '기둥 ' + (i + 1), 'box', cX + c[0], 0.85, cZ + c[1], 0.5, 5.1, 0.5, C.rail));
add(p, 'Arduino Mega 2560', 'box', cX + 5.6, 4.95, cZ + 9.0, 10.15, 1.5, 5.33, '#1971c2', { badge: '아두이노 메가', dim: 'Mega 2560 10.2×5.3' });
add(p, '라즈베리파이 4 (관제)', 'box', cX + 15.3, 5.05, cZ + 9.0, 8.5, 1.7, 5.6, '#2f9e44', { badge: '라즈베리파이 (관제)', dim: 'Pi 4 8.5×5.6' });
add(p, 'MB-102 브레드보드 (센서 레일)', 'box', cX + 9.25, 4.65, cZ + 3.2, 16.5, 0.9, 5.5, '#f8f9fa', { dim: 'MB-102 16.5×5.5' });
add(p, '만능기판 #2 팬 보드', 'box', cX + 5, -0.45, cZ + 3.8, 9, 1.5, 7, PCB, { dim: '팬 보드 9×7 (가정)' });
add(p, '만능기판 #1 서보 보드', 'box', cX + 15, -0.45, cZ + 3.8, 9, 1.5, 7, PCB, { dim: '서보 보드 9×7 (가정)' });
[1, 2, 3].forEach(i => add(p, 'AOD4184 MOSFET #' + i, 'box', cX + 2.4 + (i - 1) * 4.2, -0.5, cZ + 9.6, 3.5, 1.4, 1.6, '#c92a2a', i === 1 ? { dim: 'AOD4184 3.5×1.6 ×3' } : {}));
add(p, '일체형 레버 · 퓨즈 홀더 자리', 'box', cX + 16.8, -0.5, cZ + 9.6, 5.4, 1.6, 3.2, '#f08c00', { dim: '레버 · 퓨즈 홀더 자리 (가정)' });
add(p, 'RGB LED #1 (상태 표시)', 'box', 62.6, 8, -8.95, 2, 1.5, 0.5, '#fab005', { badge: 'LED 상태', dim: 'RGB LED 약 2×1.5 (확인 필요) · D41 · D42 · D43' });

/* 27 멀티탭 · 어댑터 (v4): 6구 멀티탭 2개 (박지원 12/22 "8구가 아니라 6구 2개") · 제어부 뒤 책상 위 · 응결수 병(6)과 배수 호스는 앞쪽(z 5 ~ 12)이라 약 40 떨어짐
   A = 12V 어댑터만 (A1 ~ A3) · B = 5V 충전기와 파이 (B1 ~ B3) · power.md의 구 번호와 같음 · 스위치가 하나뿐이어도 A만 끄면 12V가 모두 꺼짐 💡
   B를 제어부 바로 뒤에 둔 이유: USB-A 탈피 케이블이 짧음 (50cm) · 두 개를 한 줄로 놓아야 책상 깊이(62 · 가정) 안에 들어감
   멀티탭 · 어댑터 크기는 모두 가정 → 실물을 재고 고침 */
p = '27 6구 멀티탭 2개 · 어댑터 (제어부 뒤 책상 위 · 물과 반대쪽 · 크기는 실측 전)';
const sL = 34, sZ = cZ - 14, sA = WT - 12, sB = WT + 23;       // 가운데: A (26, -35) · B (61, -35)
add(p, '멀티탭 A (6구 · 12V 어댑터만)', 'box', sA, 0.1, sZ, sL, 4.2, 6.5, '#f8f9fa', { badge: '멀티탭 A (6구) 12V', dim: '6구 멀티탭 34×6.5×4.2 (가정)' });
add(p, '멀티탭 B (6구 · 5V 충전기 · 파이)', 'box', sB, 0.1, sZ, sL, 4.2, 6.5, '#f8f9fa', { badge: '멀티탭 B (6구) 5V · 파이', dim: '6구 멀티탭 34×6.5×4.2 (가정)' });
const hole = (c, i) => c - 17.5 + i * 5;                        // 왼쪽부터 1 ~ 6
[['A', sA], ['B', sB]].forEach(([n, c]) => { for (let i = 1; i <= 6; i++) add(p, '구 ' + n + i, 'cyl', hole(c, i), 2.2, sZ, 3.8, 0.1, 3.8, '#adb5bd'); });
add(p, 'B1 · SRM05020 #1 (5V 2A · 서보 보드)', 'box', hole(sB, 1), 4.2, sZ, 4, 4, 4, '#343a40', { dim: '5V 충전기 (가정)' });
add(p, 'B2 · SRM05020 #2 (5V 2A · 센서 레일)', 'box', hole(sB, 2), 4.2, sZ, 4, 4, 4, '#343a40');
add(p, 'B3 · W&T 5V 3A (라즈베리파이)', 'box', hole(sB, 3), 4.2, sZ, 4, 4, 4, '#343a40');
add(p, '12V 10A 어댑터 #1 (구 A1 · 제습)', 'box', WT + 20, 0, cZ - 6, 17, 4, 7, '#212529', { badge: '어댑터 자리', dim: '12V 10A 어댑터 17×7×4 (가정)' });
add(p, '12V 10A 어댑터 #2 (구 A2 · 재가열)', 'box', WT + 2, 0, cZ - 6, 17, 4, 7, '#212529');
add(p, '12V 5A 어댑터 (구 A3 · 팬 보드)', 'box', WT - 14, -0.25, cZ - 6, 12, 3.5, 5, '#212529', { dim: '12V 5A 어댑터 12×5×3.5 (가정)' });
const yP = yB0 + 14;   // 관통부 높이 (B 바닥에서 14)
add('24 케이블 관통부 (B 뒷벽 · 그로밋 + 실리콘)', '관통부', 'box', WB / 2, yP, -z0 - 0.3, 8, 3, 0.6, '#343a40', { dim: '케이블 관통부 8×3' });

/* ---------- 센서 (v4.1 · 박지원 12/22: "필요한 것만" · "같은 목적의 센서끼리 이름을 통일") ----------
   이름 = 종류-자리(역할) · 같은 종류는 같은 색 · 종류가 같은 것끼리 서로 비교하고 함께 보정함 · 까닭과 계산은 parts/integration/sensors.md
   v4 → v4.1: DHT11 6 → 3 · MQ-135 3 → 2 (바깥문 ② 뺌) · BH1750 뺌 · S 번호를 목적 순서로 다시 매김 (옛 번호 표도 sensors.md) */
const S = (part, name, x, y, z, sx, sy, sz, color, badge, extra) => add(part, name, 'box', x, y, z, sx, sy, sz, color, Object.assign({ badge }, extra || {}));
/* 센서 기둥: 작업 높이 한가운데(P12 Pro 바람길 가운데 x 12) · PM-G7 바로 앞 · 플랩 1 · 2 문틀(z 3.5)과 안 겹침 */
const yM = yB0 + 14.5, zM = 3.1;
p = 'S1 온습도·기압-청정 (메인 · 기준) — AHT20+BMP280 온도 · 습도 · 기압 (파이 3.3V I2C)';
S(p, 'AHT20+BMP280 기판', 12, yM, zM + 0.6, 2, 1.5, 0.4, C.thMain, '★ 온습도·기압-청정 (메인)', { main: true, dim: 'AHT20+BMP280 2.0×1.5 (가정)' });
add(p, '센서 기둥', 'box', 12, yB0 + 7.8, zM, 0.5, 15.6, 0.5, '#888');
add(p, '센서 가로대', 'box', 12, yM, zM + 0.3, 9.4, 0.5, 0.2, '#888');
for (const [k, x] of [[1, 14.3], [2, 16]]) {
  add(p, '보정 자리 ' + k + ' (보정할 때만 DHT11을 꽂음 · 운전할 때는 비움)', 'box', x, yM, zM + 0.6, 1.3, 2.2, 0.6, C.th, { op: 0.18 });
}
S('S2 온습도-청정 (예비) — DHT11 (메가 D23 · 메인 바로 옆)', 'DHT11', 9.4, yM, zM + 0.7, 1.6, 2.2, 0.6, C.th, '온습도-청정 (예비)', { dim: 'DHT11 1.6×2.2×0.6' });
S('S3 온습도-HEPA 앞 (감시) — DHT11 (메가 D36)', 'DHT11', 20, yF1 + 2, z0 - 1.5, 1.6, 2.2, 0.6, C.th, '온습도-HEPA 앞 (감시)');
S('S4 온습도-외기 (비교) — DHT11 (메가 D40 · 외기 흡입구 옆)', 'DHT11', xR(23), yA1 + 1.1, 7.5, 1.6, 2.2, 0.6, C.th, '온습도-외기 (비교)');
S('S5 가스-외기 (기준) — MQ-135 (메가 A2 · 외기 흡입구 옆)', 'MQ-135', xR(22), yA1 + 1.1, -8, 3.2, 2.2, 2, C.mq, '가스-외기 (기준)', { dim: 'MQ-135 3.2×2' });
// 리턴 플랩 3 왼쪽 0.7cm 옆: 빠져나가는 공기를 재고 히터 열도 바로 나감 · 플랩은 구멍 안에서만 돌아 안 닿음
S('S6 가스-청정 (비교) — MQ-135 (메가 A4 · 리턴 플랩 3 옆)', 'MQ-135', 5.2, yB0 + 1.1, -3.5, 3.2, 2.2, 2, C.mq, '가스-청정 (비교)');
p = 'S7 먼지-청정 (메인) — PM-G7 (메가 D17 · 작업 높이)';
S(p, 'PM-G7', 12, yB0 + 11, 1, 4.8, 1.2, 3.7, C.pm, '먼지-청정 (메인)', { dim: 'PM-G7 4.8×3.7×1.2' });
add(p, '받침대', 'cyl', 12, yB0 + 5.2, 1, 0.5, 10.4, 0.5, '#888');
// v4.1: B 뒷벽 밖 → 윗면. 외기 센서 3개(온습도 · 가스 · 먼지)를 들어오는 바깥 공기 옆 한곳에 모음
S('S8 먼지-외기 (비교) — PPD42NS (메가 D25 · 세워서 · 윗면)', 'PPD42NS', 8, yA1 + 2.95, -8, 4.5, 5.9, 2.2, C.pm, '먼지-외기 (비교)', { dim: 'PPD42NS 5.9×4.5×2.2' });
p = 'S9 차압-청정↔외기 — SDP810 (메가 D20 · D21 · B 뒷벽 밖)';
const yS9 = yB0 + hB / 2;
S(p, 'SDP810', WB - 5, yS9, -z0 - 1.4, 3.2, 1.8, 1.8, C.dp, '차압-청정↔외기');
seg(p, '포트 → 청정 구역 (뒷벽 중간 높이)', [WB - 5, yS9, -z0 - 0.5], [WB - 5, yS9, -z0 + 1], 0.36, C.dp);
seg(p, '포트 → 실내', [WB - 5, yS9, -z0 - 2.3], [WB - 5, yS9, -z0 - 5], 0.36, C.dp);
// v4 💡: x 31(가운데) → 26.6(안쪽 문 쪽). 가운데는 바깥문이 지나가는 자리(x 28 ~ 38)라 열린 문을 사람으로 볼 수 있음
S('S10 사람-에어샤워실 — HC-SR04 초음파 (메가 D34 · D35 · 서는 자리 앞)', 'HC-SR04', WB + 2.6, dY, z0 - 0.8, 4.5, 2, 1.5, C.us, '사람-에어샤워실', { op: 0.7 });
S('S11 방열판-제습 (얼음 막기) — NTC (메가 A0 · 작은 방열판 탭)', 'NTC', WT - 0.05, yk4 - 1.6, 2.7, 0.6, 0.6, 0.6, C.ntc, '방열판-제습');
S('S12 방열판-재가열 (과열 막기) — NTC (메가 A1 · 큰 방열판 옆)', 'NTC', WT - 0.35, yk7 - 3.0, 5.3, 0.6, 0.6, 0.6, C.ntc, '방열판-재가열');

/* 25 카메라 리본 경로는 v4에서 뺌 (3D에 선을 그리지 않음 · 박지원 12/22) → 길이 계산은 tools/camera_ribbon.py · camera-ribbon.md에 그대로 */

/* 30 전시 배치 (v4 · 처음에는 숨김): 외부 사람 감지 카메라 — 결정 33 · vision.md 5장 · 숫자는 pi/vision/rig-plan.py (6mm 렌즈 · 5배 매트)
   실제 크기(cm)라 모형보다 훨씬 큼 → 부품 목록의 눈 모양이나 '전시 배치' 단추로만 보임 · 겹침 검사 · 재단표에는 안 들어감
   책상 높이 72 · 매트와 책상 사이 30은 가정 */
const EXH = '30 전시 배치 · 외부 사람 감지 카메라 HQ IMX477 (실제 크기 · 처음에는 숨김)';
{
  p = EXH;
  const k = 5, fy = -2 - 72, mW = WT * k, mD = D * k, mx = WT / 2, mz0 = z0 + 20 + 30, mz1 = mz0 + mD;   // 매트 뒤 끝 · 앞 끝
  const camH = 230, dist = 210, tilt = 27.9, hf = 55.3, vf = 42.9;
  const cp = new THREE.Vector3(mx, fy + camH, mz1 + dist);
  add(p, '책상 (모형 자리 · 높이 72 가정)', 'box', mx, -2 - 1.5, -8, 120, 3, 62, '#d9c27a', { op: 0.35 });
  add(p, '바닥 매트 B 칸 (5배)', 'box', mx - mW / 2 + WB * k / 2, fy + 0.2, (mz0 + mz1) / 2, WB * k, 0.4, mD, '#a5d8ff', { op: 0.8, dim: '바닥 매트 1.9×1.0m · 모형 평면 5배' });
  add(p, '바닥 매트 D 칸 (에어샤워 · 5배)', 'box', mx + mW / 2 - WD * k / 2, fy + 0.2, (mz0 + mz1) / 2, WD * k, 0.4, mD, '#ffd8a8', { op: 0.8, badge: '매트 D 칸' });
  [[-1, 0], [1, 0], [-1, 1], [1, 1]].forEach(([s, e], i) => add(p, 'ArUco 마커 ' + (i + 1), 'box', mx + s * (mW / 2 - 9), fy + 0.5, e ? mz1 - 9 : mz0 + 9, 15, 0.2, 15, '#212529'));
  add(p, '스탠드 기둥', 'cyl', cp.x, fy + camH / 2, cp.z + 6, 3, camH, 3, '#495057', { dim: '카메라 높이 2.3m' });
  add(p, '스탠드 받침', 'cyl', cp.x, fy + 1, cp.z + 6, 50, 2, 50, '#495057');
  add(p, 'HQ 카메라 IMX477 + 6mm 렌즈 (아래로 27.9°)', 'box', cp.x, cp.y, cp.z, 4, 4, 7, C.cam, { rx: -tilt, badge: '외부 HQ 카메라 (사람 감지)', dim: '매트 앞 끝까지 2.10m · 아래로 27.9°' });
  add(p, '비전 Pi 4 (스탠드에 고정)', 'box', cp.x, cp.y - 40, cp.z + 9, 8.5, 5.6, 2, '#2f9e44', { badge: '비전 Pi 4' });
  const vL = 300, v = new THREE.Vector3(0, -Math.sin(tilt * Math.PI / 180), -Math.cos(tilt * Math.PI / 180));
  const vc = cp.clone().add(v.clone().multiplyScalar(vL / 2)), ve = new THREE.Euler().setFromQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.clone().negate()), 'XYZ');
  add(p, '촬영 범위 (55.3° × 42.9°)', 'cone', vc.x, vc.y, vc.z, 2 * vL * Math.tan(hf * Math.PI / 360), vL, 2 * vL * Math.tan(vf * Math.PI / 360), '#ffd43b', { op: 0.1, rx: ve.x * 180 / Math.PI, ry: ve.y * 180 / Math.PI, rz: ve.z * 180 / Math.PI });
}

// 3D 화면 제목 · 정면도에 찍히는 버전과 고친 시각. 고칠 때마다 바꾸면 화면과 저장 칸(브라우저)이 함께 새로 바뀜
const REV = { ver: 'v4.1', date: '2026-12-22 21:35' };
const doc = { v: 41, rev: REV, objects: objs, hidden: [EXH] };
fs.writeFileSync('seed.json', JSON.stringify(doc));
console.log('objects', objs.length, 'parts', new Set(objs.map(o => o.part)).size, 'H', yA1);
