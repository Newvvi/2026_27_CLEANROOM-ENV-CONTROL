#!/usr/bin/env node
/* 3D 설계의 원본 — 치수와 자리는 모두 여기서 고쳐요. 나머지(JSON · 3D 페이지 · 그림 · 표)는 make_all.py가 다시 만들어요.
   실행: python3 도면_생성코드/make_all.py   (three r128은 3D 페이지 안에 든 것을 꺼내 써요)

   좌표 (cm): x 왼쪽 → 오른쪽 (0 = B 왼벽) · y 아래 → 위 (−2 = 책상, 0 = 상자 바닥) · z 뒤 → 앞 (−10 = 뒷벽, +10 = 정면)
   벽 두께는 0으로 그려요. 판 두께(우드락 5T)는 재단표(tools/cut_sheet.py)에서 더해요.
   3D 페이지에는 보기가 두 가지예요. 투명 보기는 벽을 비치는 구역으로, 우드락 보기는 맨 아래 walls의 판을 덧그려요. */
const fs = require('fs');
const THREE = require('three');

const REV = { ver: 'v6.2', date: '2026-12-31' };   // 3D 페이지와 모든 그림의 제목이 이 값을 읽어요

const objs = [];
let n = 0;
const R = v => Math.round(v * 100) / 100;
const f = v => String(R(v));
const rad = d => d * Math.PI / 180;
const deg = r => r * 180 / Math.PI;
const V = (...a) => new THREE.Vector3(...a);
const C = {
  air: '#2b7bd6', water: '#1a9e6e', door: '#e8891c', stop: '#c92a2a', cold: '#8cc3ee', hot: '#f0907a',
  thMain: '#0b5563', th: '#3bc9db', pm: '#7a4fc4', dp: '#d6336c', ntc: '#f59f00', us: '#364fc7', cam: '#222', servo: '#333', sg90: '#4263eb',
  wood: '#d9c27a', rail: '#6c757d', bottle: '#a5d8ff', gasket: '#495057', alu: '#ced4da', mq: '#e67700', foil: '#adb5bd', tray: '#74c0fc'
};

/* ---------- 그리기 도우미 ---------- */
function add(part, name, type, x, y, z, sx, sy, sz, color, extra) {
  const o = Object.assign({ id: 'o' + (++n), name, part, type, x: R(x), y: R(y), z: R(z), sx: R(sx), sy: R(sy), sz: R(sz), rx: 0, ry: 0, rz: 0, color, op: 1 }, extra || {});
  ['rx', 'ry', 'rz'].forEach(k => { o[k] = R(o[k]); });
  objs.push(o);
  return o;
}
/* 실물 모양 붙이기: 모양은 part_shapes.js가 만들고, 여기서는 종류 · 실물 크기 · 방향만 정해요.
   size = 모양 기준 폭 · 높이 · 깊이 (cm), right · up = 모양의 오른쪽과 위쪽이 향하는 곳, off = 물체 가운데에서 옮길 거리.
   물체(상자)는 겹침 검사와 도면이 쓰는 자리라서 그대로 두고, 3D 페이지가 그 자리에 실물 모양을 그려요. */
const X = V(1, 0, 0), Y = V(0, 1, 0), Z = V(0, 0, 1), neg = v => v.clone().negate();
function real(o, k, size, right = X, up = Y, off = [0, 0, 0]) {
  const e = new THREE.Euler().setFromRotationMatrix(new THREE.Matrix4().makeBasis(right, up, right.clone().cross(up)), 'XYZ');
  o.shape = { k, s: size, r: [e.x, e.y, e.z].map(v => Math.round(deg(v)) + 0), o: off.map(R), b: [o.sx, o.sy, o.sz] };
  return o;
}
const drawnBy = o => { o.shape = { k: '' }; return o; };          // 옆 물체의 실물 모양에 이미 들어 있어 따로 그리지 않는 것
/* 부품 크기 (폭 · 높이 · 두께). 임건우의 부품 3D에 있는 값이에요. 실물을 재면 여기만 고쳐요.
   touch · amber · buz · reed는 사진 비율로 본 추정이에요. */
const SZ = {
  aht: [2.0, 0.45, 1.6], dht: [3.2, 1.4, 0.8], mq: [2.0, 2.36, 3.2], pmg7: [4.7, 1.2, 3.6], ppd: [4.4, 5.9, 1.6], sdp: [2.8, 2.4, 1.8], hc: [4.5, 2.0, 1.5],
  rfid: [6, 4, 0.5], lcd: [8, 3.6, 1.9], rgb: [2.4, 1.26, 2.0], btn: [3, 1.5, 2.2], touch: [2.4, 0.9, 2.0], amber: [3, 1.0, 2.2], buz: [1.9, 1.2, 1.5], reed: [1.9, 0.6, 1.5], water: [2, 6, 0.4], ov: [2.5, 2.4, 0.9], sg90: [2.3, 2.9, 1.2], sf: [3.25, 2.73, 1.63],
  mega: [10.15, 1.26, 5.33], shield: [10, 2.0, 5.8], pi4: [8.5, 1.95, 5.6], fet: [3.4, 1.2, 1.7]
};
const zone = (part, name, x0, y0, z0, x1, y1, z1, color, op, extra) =>
  add(part, name, 'zone', (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, color || '#aac4e0', Object.assign({ op: op || 0.05 }, extra || {}));
const DOOR_OPEN = 25;   // 그림에서 문을 열어 둔 각도
/* 사람이 지나는 문 2개 (안쪽 문 · 바깥문): 벽 구멍 5×8, 턱은 아래에만 우드락 0.5 → 지나는 자리 5×7.5.
   문짝(우드락 5T)은 구멍보다 사방 0.05~0.1 작아서 구멍 안에 쏙 들어가고, 열리는 쪽 면에 붙인 투명 필름이 옆과 위로 0.5 넓어서
   닫히면 벽에 닿아 멈추고 틈을 덮어요. 경첩 쪽 0.5는 벽에 붙여 경첩을 겸해요 (제안).
   자석을 둘레에 다 붙이지 않는 까닭: 서보 SF006C의 클러치가 0.9kgf·cm부터 미끄러져서, 경첩에서 5.3cm 떨어진 자석 자리는 약 170gf까지만 당길 수 있어요.
   조각 하나를 20gf로 잡으면 2개에 40gf · 0.21kgf·cm → 클러치 값의 23% (계산). 비상 정지로 서보 힘이 풀려도 손으로 쉽게 열려요. */
const WALK = { w: 5, h: 8, sill: 0.5, leafW: 4.8, leafH: 7.4, lap: 0.5 };
const turned = (xw, z0, r, k, extra) => {                  // 열린 문에 붙은 것: 경첩에서 r, 문 면에서 k(+x 쪽이 +)
  const t = rad(DOOR_OPEN);
  return { x: xw - r * Math.sin(t) + k * Math.cos(t), z: z0 + r * Math.cos(t) + k * Math.sin(t), e: Object.assign({ ry: -DOOR_OPEN }, extra || {}) };
};
function walkDoor(part, xw, z0, yb) {
  const { w, h, sill, leafW, leafH, lap } = WALK, y0 = yb + sill, yc = y0 + (h - sill) / 2, top = yb + h + lap;
  let q = turned(xw, z0, w / 2, 0, { dim: `문짝 ${leafW}×${leafH} · 벽 구멍 ${w}×${h}` });
  add(part, '문', 'box', q.x, yc, q.z, 0.5, leafH, leafW, C.door, q.e);
  add(part, '문턱 (아래에만 · 우드락 5T)', 'box', xw, yb + sill / 2, z0 + w / 2, 0.5, sill, w, C.stop, { dim: `문턱 ${w}×${sill} · 지나는 자리 ${w}×${h - sill}` });
  q = turned(xw, z0, (w + lap) / 2, -0.26, { op: 0.35, dim: `투명 필름 0.2mm ${w + 2 * lap}×${f(top - y0)} · 옆과 위로 ${lap} 넓게` });
  add(part, '투명 필름 (문 쪽 · 멈춤과 틈 막기)', 'box', q.x, (y0 + top) / 2, q.z, 0.02, top - y0, w + lap, '#74c0fc', q.e);
  add(part, '투명 필름 (경첩 쪽 · 벽에 붙임)', 'box', xw - 0.26, (y0 + top) / 2, z0 - lap / 2, 0.02, top - y0, lap, '#74c0fc', { op: 0.35 });
  [[yb + h - 0.8, '위'], [y0 + 0.8, '아래']].forEach(([y, n], i) => {
    add(part, `고무자석 조각 ${n} (벽을 파서 면과 같게 · 당기는 힘 20gf까지)`, 'box', xw - 0.15, y, z0 + w + 0.27, 0.2, 1, 0.4, '#5c3d2e', i ? {} : { dim: '고무자석 1×0.4 ×2 · 합쳐 40gf까지 (계산)' });
    q = turned(xw, z0, w + 0.27, -0.29);
    add(part, `얇은 철 조각 ${n} (문 쪽)`, 'box', q.x, y, q.z, 0.04, 1, 0.4, '#dee2e6', q.e);
  });
}
/* 문 닫힘 스위치: 리드 스위치 KY-021은 문이 열리는 쪽의 반대 면에서 구멍 바로 옆 벽에, 네오디뮴 자석은 문짝의 같은 면 끝에 붙여요.
   문이 닫히면 자석 가운데와 기판 가운데가 약 1.8cm예요. 고무자석 조각과는 위아래로 약 3cm라, 고무자석에 붙지 않는지 봐야 해요 (확인 필요).
   선은 벽 쪽 KY-021에만 있어서, 움직이는 문에는 선이 없어요. */
function doorSwitch(part, xw, z0, y, pin, badge) {
  const { w } = WALK, q = turned(xw, z0, w - 0.8, 0.375);
  real(add(part, `리드 스위치 KY-021 (문 구멍 옆 벽 · 쉴드 ${pin})`, 'box', xw + 0.25 + SZ.reed[1] / 2, y, z0 + w + 0.2 + SZ.reed[2] / 2, SZ.reed[1], SZ.reed[0], SZ.reed[2], '#2b2f36', { badge, dim: `KY-021 1.9×1.5 (추정) · ${pin}` }), 'ky021', SZ.reed, Y, X);
  add(part, '네오디뮴 자석 Ø10 (문 쪽 · 선 없음)', 'cyl', q.x, y, q.z, 1, 0.25, 1, '#e9ecef', { rz: 90, ry: -DOOR_OPEN, dim: '자석 Ø10 × 2~3mm' });
}
function flap(part, name, x0, y, zc, w, d, a, extra) {
  const t = rad(a);
  return add(part, name, 'box', x0 + (w / 2) * Math.cos(t), y + (w / 2) * Math.sin(t), zc, w, 0.5, d, C.door, Object.assign({ rz: a }, extra || {}));
}
function seg(part, name, a, b, d, color, extra) {
  const A = V(...a), B = V(...b);
  const e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion().setFromUnitVectors(V(0, 1, 0), B.clone().sub(A).normalize()), 'XYZ');
  const c = A.clone().add(B).multiplyScalar(0.5);
  return add(part, name, 'cyl', c.x, c.y, c.z, d, A.distanceTo(B), d, color, Object.assign({ rx: deg(e.x), ry: deg(e.y), rz: deg(e.z) }, extra || {}));
}
function path(part, name, pts, d, color) {
  let k = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    if (V(...pts[i]).distanceTo(V(...pts[i + 1])) < 0.01) continue;
    seg(part, name + ' ' + (++k), pts[i], pts[i + 1], d, color);
  }
}
/* 휘는 선 · 호스 · 케이블: 겹침 검사와 2D 도면은 곧은 토막으로 보고, 3D는 모서리를 둥글게 이은 한 줄로 그려요 (모양은 첫 토막에 실음).
   look = { c 색, t 투명도, f 굽는 반지름 } */
function cord(part, name, pts, d, color, look = {}, extra = {}) {
  const from = objs.length;
  path(part, name, pts, d, color);
  const segs = objs.slice(from), o = segs[0], q = new THREE.Quaternion().setFromEuler(new THREE.Euler(rad(o.rx), rad(o.ry), rad(o.rz), 'XYZ')).invert();
  segs.forEach(drawnBy);
  Object.assign(o, extra);
  o.shape = Object.assign({ k: 'cord', s: [o.sx, o.sy, o.sz], r: [0, 0, 0], o: [0, 0, 0], b: [o.sx, o.sy, o.sz], w: d, p: pts.flatMap(a => V(...a).sub(V(o.x, o.y, o.z)).applyQuaternion(q).toArray().map(R)) }, look);
}
function ring(part, name, cx, y, cz, w, d, bar, h, color, extra) {
  add(part, name + ' 앞', 'box', cx, y, cz + d / 2 - bar / 2, w, h, bar, color, extra);
  add(part, name + ' 뒤', 'box', cx, y, cz - d / 2 + bar / 2, w, h, bar, color, extra);
  add(part, name + ' 왼쪽', 'box', cx - w / 2 + bar / 2, y, cz, bar, h, d - 2 * bar, color, extra);
  add(part, name + ' 오른쪽', 'box', cx + w / 2 - bar / 2, y, cz, bar, h, d - 2 * bar, color, extra);
}
/* 구멍 뚫린 앞판(z 고정)을 겹치지 않는 네모 조각으로 나눠요. 실물은 한 장이고, 조각은 그림과 겹침 검사용이에요. */
function plateTiles(x0, y0, x1, y1, holes) {
  const ys = [...new Set([y0, y1, ...holes.flatMap(h => [h[1], h[3]])])].filter(y => y >= y0 && y <= y1).sort((a, b) => a - b), done = [];
  let open = [];
  for (let i = 0; i < ys.length - 1; i++) {
    const m = (ys[i] + ys[i + 1]) / 2, row = [];
    let x = x0;
    holes.filter(h => h[1] < m && h[3] > m).sort((a, b) => a[0] - b[0]).forEach(h => { if (h[0] > x) row.push([x, h[0]]); x = Math.max(x, h[2]); });
    if (x < x1) row.push([x, x1]);
    const next = row.map(([a, b]) => { const o = open.find(q => q[0] === a && q[2] === b); if (o) { o[3] = ys[i + 1]; return o; } const q = [a, ys[i], b, ys[i + 1]]; done.push(q); return q; });
    open = next;
  }
  return done;
}
/* 쟁반: 바닥판 + 둘레 턱 (y0 = 쟁반 아랫면) */
function tray(part, name, cx, y0, cz, w, d, h, t, color, dim) {
  add(part, name + ' 바닥', 'box', cx, y0 + t / 2, cz, w, t, d, color, { op: 0.7, dim });
  ring(part, name + ' 턱', cx, y0 + t + (h - t) / 2, cz, w, d, t, h - t, color, { op: 0.7 });
}

/* ---------- 구역 치수 (cm) ----------
   가로 24 = P12 Pro 2개(12 + 12) · 세로 20 · B 높이 20 · C 높이 8 · A 높이 35는 들어가는 부품 크기로 정함 */
const WB = 24, WD = 14, WT = WB + WD, D = 20, z0 = D / 2;
const hC = 8, hB = 20, hH = 2, hDist = 5, hFan = 2.5, hA = 35;
const yDesk = -2;
const yB0 = hC, yB1 = yB0 + hB;      // 8 ~ 28
const yH1 = yB1 + hH;                // 30
const yD1 = yH1 + hDist;             // 35
const yF1 = yD1 + hFan;              // 37.5
const yA1 = yF1 + hA;                // 72.5
const xR = v => WT - (40 - v);       // 상류 챔버 안 장치는 오른쪽 벽(v = 40)과
const yA = v => yF1 + (v - 45.5);    // 챔버 바닥(v = 45.5)에서 잰 거리로 자리를 정해요
var p;

zone('구역', 'A 상류 챔버', 0, yF1, -z0, WT, yA1, z0, null, null, { dim: `A 상류 챔버 ${WT}×${D}×${hA} · 우드락 5T · 오른판 2겹` });
zone('구역', '분배 공간', 0, yH1, -z0, WB, yD1, z0, '#c9d9ee', null, { dim: `분배 ${WB}×${D}×${hDist} · 우드락 5T` });
zone('구역', 'B 청정 구역', 0, yB0, -z0, WB, yB1, z0, '#b8d8f0', null, { dim: `B 청정 구역 ${WB}×${D}×${hB} · 우드락 5T · 틈은 글루건 · 자른 면은 목공 풀` });
zone('구역', 'C 하부 리턴', 0, 0, -z0, WB, hC, z0, null, null, { dim: `C 리턴 ${WB}×${D}×${hC}` });
zone('구역', 'D 에어샤워실', WB, yB0, -z0, WT, yB1, z0, '#e6d3b5', null, { dim: `D 에어샤워 ${WD}×${D}×${hB} · 우드락 5T · 자른 면은 목공 풀` });
zone('구역', 'D 바닥 아래 빈 공간', WB, 0, -z0, WT, yB0, z0, '#e6d3b5', 0.1, { dim: `D 바닥 아래 ${WD}×${D}×${hC} · 조작부 선이 지나는 공간` });

/* ---------- 0 상자 경계: 하단 · 중단 · 상단 3개로 나뉘는 자리 ---------- */
p = '0 상자 경계 (패킹 · 버클 · 손잡이)';
ring(p, '하단↔중단 패킹', WT / 2, yB1, 0, WT, D, 0.8, 0.3, C.gasket);
ring(p, '중단↔상단 패킹', WT / 2, yF1, 0, WT, D, 0.8, 0.3, C.gasket);
[[4, yB1], [WT - 4, yB1], [4, yF1], [WT - 4, yF1]].forEach((c, i) => {
  real(add(p, '버클 앞 ' + (i + 1), 'box', c[0], c[1], z0 + 0.4, 1.6, 1.4, 0.6, '#212529'), 'buckle', [1.6, 1.4, 0.6]);
  real(add(p, '버클 뒤 ' + (i + 1), 'box', c[0], c[1], -z0 - 0.4, 1.6, 1.4, 0.6, '#212529'), 'buckle', [1.6, 1.4, 0.6], neg(X), Y);
});
add(p, '손잡이 왼쪽 (납작한 끈 · 재순환 관 뒤)', 'box', -0.12, yB1 - 3, -5.6, 0.2, 2, 12, '#212529', { dim: '끈 손잡이 2×12 · 관을 떼면 나와요' });   // 오른쪽 손잡이와 같은 높이 · 같은 앞뒤 자리
real(add(p, '손잡이 오른쪽', 'box', WT + 0.6, yB1 - 3, -5.6, 1, 1.2, 8, '#212529'), 'handle', [8, 1, 1.2], Z, X);   // 들어가기 LCD1602 #3을 비켜 뒤쪽으로

/* ---------- 1 ~ 3 공기가 들어오고 다시 도는 길 ---------- */
p = '1 외기 흡입구 (필터 카세트 · 바깥으로 열림 · 서보 D26)';
ring(p, '카세트 틀', xR(33), yA1 - 1, 0, 12, 12, 1, 2, C.wood);
add(p, '외기 필터 (부직포 약 1cm)', 'box', xR(33), yA1 - 1, 0, 10, 1, 10, '#e9d8a6', { dim: '외기 필터 카세트 12×12×2' });
flap(p, '외기 문 (바깥으로)', xR(27), yA1, 0, 12, 12, 30);
add(p, '문틀 턱 (안쪽)', 'box', xR(38.6), yA1 - 0.3, 0, 0.8, 0.6, 10, C.stop);
real(add(p, '서보 SG90', 'box', xR(33), yA1 + 0.6, -8.5, 2.3, 1.2, 2.9, C.sg90), 'sg90', SZ.sg90, X, Z);

/* 순환 팬은 없고 P12 Pro 2개가 만든 압력 차로 돌아요. 우드락 5T로 만든 납작한 상자 하나가 왼벽 전체를 타고 올라가요.
   아래 구멍은 C 왼벽, 위 구멍은 프리필터 위 3cm 틈이에요. 벽과는 구멍 둘레 스펀지 띠와 찍찍이로만 붙여서, 상자를 나눌 때 통째로 떼요.
   안쪽 14×4 = 56cm² (안지름 7 둥근 관은 38.5) → 계산한 압력 손실이 둥근 관의 약 0.7배. 14×3이면 약 1.2배라 1cm 더 두껍게 정했어요. */
p = '2 재순환 관 (우드락 납작 상자 · 안쪽 14×4 · 순환 팬 없음)';
const DU = { w: 14, d: 4, t: 0.5, pad: 0.3, zc: -2.5, y0: 0, y1: yA1 + 0.4 };       // 안쪽 폭(z) · 안쪽 두께(x) · 판 · 스펀지 띠
const duW = DU.w + 2 * DU.t, duH = DU.y1 - DU.y0, duX = -DU.pad - DU.t - DU.d / 2, duY = (DU.y0 + DU.y1) / 2, duOut = -DU.pad - 2 * DU.t - DU.d;   // 바깥면 x −5.3
const slotH = 2.8, slotY = yA1 - 1.5, lowH = 4, lowY = DU.y0 + DU.t + lowH / 2 + 0.2;
add(p, '벽 쪽 판 (구멍 2개)', 'box', -DU.pad - DU.t / 2, duY, DU.zc, DU.t, duH, duW, C.wood, { op: 0.35, dim: `벽 쪽 판 ${f(duW)}×${f(duH)} · 위 14×2.8 · 아래 14×4` });
add(p, '옆판 뒤', 'box', duX, duY, DU.zc - (DU.w + DU.t) / 2, DU.d, duH, DU.t, C.wood, { op: 0.7, dim: `옆판 ${DU.d}×${f(duH)}` });
[[DU.y0 + DU.t / 2, '아래'], [DU.y1 - DU.t / 2, '위']].forEach(([y, w]) => add(p, `막는 판 ${w}`, 'box', duX, y, DU.zc, DU.d, DU.t, DU.w, C.wood, { op: 0.8 }));
add(p, '벽 구멍 14×4 (아래)', 'box', -0.15, lowY, DU.zc, 0.32, lowH, DU.w, '#343a40', { dim: '아래 구멍 14×4 (하부 리턴)' });
add(p, '벽 구멍 14×2.8 (위)', 'box', -0.15, slotY, DU.zc, 0.32, slotH, DU.w, '#343a40', { dim: '위 구멍 14×2.8 (프리필터 위)' });
[[lowY + lowH / 2 + 0.3, '아래'], [slotY - slotH / 2 - 0.3, '위']].forEach(([y, w]) => add(p, `스펀지 띠 ${w} (구멍 둘레)`, 'box', -0.15, y, DU.zc, DU.pad, 0.6, duW, C.gasket));
[[14, '1'], [44, '2']].forEach(([y, w]) => add(p, `찍찍이 ${w}`, 'box', -0.15, y, DU.zc, DU.pad, 3, 8, C.rail));

/* 전시용 바람 천: 관 속 공기가 아래에서 위로 흐르는 것을 보여 줘요. 높이 세 곳에 아래 끝만 붙인 얇은 천이 바람에 들려 위로 날려요.
   화살표(공기 흐름 보기)와 달리 늘 있는 부품이라, 바람이 부는 모습으로 그려요.
   들리는 조건은 1.2 × 바람의 힘(q) > 천의 무게. 마스크 겉감 30g/m²이면 약 0.64m/s부터이고, 관은 30m³/h에서 약 1.5m/s예요 (계산, 시험 전).
   창은 관람객이 서는 정면(옆판 앞)과 왼쪽(앞판)에 내고, 꼬치를 하나 더 앞에 둬서 천이 창 필름에 닿지 않아요. 속 버팀(높이 1/3 · 2/3)은 창 사이에 있어요. */
const WV = { z: 1.5, w: 2, l: 8, h: 17, fw: 3, sw: 10, sz: -1 };      // 꼬치 앞뒤 자리 · 천 폭과 길이 · 창 높이 · 앞 창 폭 · 왼쪽 창 폭과 가운데
const wvF = DU.zc + DU.w / 2 + DU.t;                                  // 옆판 앞의 바깥면
/* 창을 낸 판 2장: 창 둘레 조각으로 나눠 그려요 (실제로는 한 장에 구멍 3개). at(가운데, 폭, y0, y1) = 조각 하나 */
const WVY = [5.5, 28, 51];
function winPanel(name, c, w, wc, ww, at) {
  const rows = [DU.y0, ...WVY.flatMap(y => [y, y + WV.h]), DU.y1];
  for (let i = 0; i < rows.length; i += 2) at(`${name} 조각 (창 사이 ${i / 2 + 1})`, c, w, rows[i], rows[i + 1]);
  [[c - w / 2, wc - ww / 2], [wc + ww / 2, c + w / 2]].forEach(([a, b], i) => WVY.forEach((y, k) => at(`${name} 조각 (창 옆 ${k + 1}-${i + 1})`, (a + b) / 2, b - a, y, y + WV.h)));
}
winPanel('앞판 (바깥)', DU.zc, duW, WV.sz, WV.sw, (nm, c, w, y0, y1) => add(p, nm, 'box', duOut + DU.t / 2, (y0 + y1) / 2, c, DU.t, y1 - y0, w, C.wood, { op: 0.8, ...(nm.includes('사이 1)') ? { dim: `앞판 ${f(duW)}×${f(duH)} · 우드락 5T` } : {}) }));
winPanel('옆판 앞', duX, DU.d, duX, WV.fw, (nm, c, w, y0, y1) => add(p, nm, 'box', c, (y0 + y1) / 2, DU.zc + (DU.w + DU.t) / 2, w, y1 - y0, DU.t, C.wood, { op: 0.8 }));
[['아래', 5.5, 13.5], ['가운데', 28, 36], ['위', 51, 58.5]].forEach(([w, y0, yb], k) => {
  const yc = y0 + WV.h / 2;
  add(p, `투명 필름 · 관 앞 ${w} (0.2mm)`, 'box', duX, yc, wvF + 0.02, WV.fw + 1.6, WV.h + 1.6, 0.02, '#74c0fc', { op: 0.08, ...(k ? {} : { dim: `앞 창 ${WV.fw}×${WV.h}` }) });
  add(p, `투명 필름 · 관 왼쪽 ${w} (0.2mm)`, 'box', duOut - 0.02, yc, WV.sz, 0.02, WV.h + 1.6, WV.sw + 1.6, '#74c0fc', { op: 0.08, ...(k ? {} : { dim: `왼쪽 창 ${WV.sw}×${WV.h}` }) });
  add(p, `꼬치 ${w} (천을 붙임 · Ø3mm)`, 'box', duX, yb, WV.z, DU.d, 0.3, 0.3, C.wood);
  add(p, `꼬치 ${w} (천이 창에 안 닿게 막음 · Ø3mm)`, 'box', duX, yb + 2.5, WV.z + 0.8, DU.d, 0.3, 0.3, C.wood);
  [[15, 40, 25], [30, 15, 45], [20, 45, 10]][k].reduce(([y, z], a, i) => {
    const l = WV.l / 3, dy = l * Math.cos(rad(a)), dz = -l * Math.sin(rad(a));
    add(p, `바람 천 ${w} ${i + 1} (마스크 겉감 · 아래 끝만 고정)`, 'box', duX, y + dy / 2, z + dz / 2, WV.w, l, 0.04, '#1c7ed6', { rx: -a, ...(k + i ? {} : { dim: `바람 천 ${WV.w}×${WV.l} · 3곳` }) });
    return [y + dy, z + dz];
  }, [yb, WV.z - 0.17]);
});

p = '3 프리필터 서랍 (틀 2 · 부직포 1)';
ring(p, '서랍 틀', WT / 2, yA1 - 4, 0, WT - 1, D - 1, 1, 2, C.wood);
add(p, '프리필터 부직포', 'box', WT / 2, yA1 - 4, 0, WT - 3, 1, D - 3, '#f3e9c6', { dim: `프리필터 서랍 ${WT - 1}×${D - 1}×2` });
real(add(p, '손잡이', 'box', WT / 2, yA1 - 4, z0 + 0.5, 6, 0.8, 1, C.servo), 'handle', [6, 1, 0.8], X, Z);

/* ---------- 4 · 7 펠티어 키트 JK-A-CH1 + TEC1-12706 (오른쪽 벽) ----------
   치수는 판매자 그림이라 실물을 재고 구멍을 뚫어요. 벽은 우드락 5T 2겹(x 38 ~ 39) + 패드 0.1.
   side +1: 큰 방열판이 밖(제습) · side −1: 큰 방열판이 안(재가열, 뒤집어 설치)
   바람은 핀의 양 끝으로만 나가요. 그래서 핀 방향이 곧 바람 방향이에요.
   제습: 핀 세로 → 물이 아래로 흐르고 바람은 위아래로. 재가열(rot): 90° 돌려 핀 가로 → 더운 바람이 앞뒤로 나가 위의 물받이로 안 가요.
   앵글은 핀 끝을 막지 않게: 제습은 2cm 조각 4개, 재가열은 핀과 나란한 위아래 10cm 2개. */
const WALL_T = 1.0, PAD = 0.1, TEC_T = 0.4;
const SP_Y = 7.2, SP_Z = 7.7, HOLE_Y = SP_Y + 0.2, HOLE_Z = SP_Z + 0.2;   // 단열 스펀지 + 사방 1mm
function kitJK(g, yc, side, coldName, hotName, rot = false) {
  const yz = (a, b) => rot ? [b, a] : [a, b];                     // [세로 y, 앞뒤 z] · rot면 서로 바꿈
  const across = rot ? Y : Z;                                     // 핀이 줄지어 서는 방향
  const face = side > 0 ? WT + WALL_T : WT;                       // 큰 방열판 쪽 벽면
  const at = (d, t) => face + side * (PAD + d + t / 2);           // 큰 방열판 쪽으로 d ~ d+t
  const back = (d, t) => face + side * (PAD - d - t / 2);         // 작은 방열판 쪽으로 d ~ d+t
  add(g, '벽 구멍 7.4×7.9 (실물 실측 뒤 뚫기)', 'box', WT + WALL_T / 2, yc, 0, WALL_T, ...yz(HOLE_Y, HOLE_Z), '#343a40', { op: 0.18, dim: '벽 구멍 약 7.4×7.9 = 스펀지 + 사방 1mm (스펀지 7.2×7.7은 사진 비율 추정 · 실물을 재고 뚫기)' });
  real(add(g, '펠티어 소자 TEC1-12706', 'box', back(0, TEC_T), yc, 0, TEC_T, 4, 4, '#222'), 'tec1', [4, TEC_T, 4], Z, X);
  const out = side > 0 ? X : neg(X), inn = neg(out);              // 벽 밖(큰 방열판) 쪽 · 작은 방열판 쪽
  real(add(g, '키트 단열 스펀지 (포함)', 'box', back(0, TEC_T), yc, 0, TEC_T, ...yz(SP_Y, SP_Z), '#fff3bf', { op: 0.6, dim: '스펀지 바깥 약 7.2×7.7 (사진 비율 추정 · 가운데 4×4 뚫림)' }), 'jk_gasket', [SP_Z, TEC_T, SP_Y], across, X);
  real(add(g, '큰 방열판 바닥 (' + hotName + ')', 'box', at(0, 0.5), yc, 0, 0.5, ...yz(9.5, 10), C.hot, { dim: '큰 방열판 10×9.5×2.5 (판매자 그림)' }), 'jk_base', [10, 0.5, 9.5], across, inn);
  real(add(g, '큰 방열판 핀 (' + hotName + ')', 'box', at(0.5, 2.0), yc, 0, 2.0, ...yz(9.5, 10), C.hot, { op: 0.8 }), 'jk_fins', [10, 2.0, 9.5], across, out);
  real(add(g, '큰 팬 90×90×25 (12V 2선)', 'box', at(2.5, 2.5), yc, 0, 2.5, 9, 9, '#495057', { dim: '큰 팬 9×9×2.5 · 12V 2선' }), 'fan_kit_big', [9, 2.5, 9], side > 0 ? Z : neg(Z), out);
  // 작은 방열판은 바닥판에 모양 전체(핀 9장 · 볼트)를 실어요. 핀 9개는 겹침 검사와 도면용이에요
  real(add(g, '작은 방열판 바닥 (' + coldName + ')', 'box', back(TEC_T, 0.4), yc, 0, 0.4, ...yz(4.5, 6.5), C.cold, { dim: '작은 방열판 4.5×6.5×3 · 양 끝 탭에 볼트 (판매자 그림)' }), 'jk_small', [6.5, 3, 4.5], across, inn, [inn.x * 1.3, 0, 0]);
  for (let i = 0; i < 9; i++) drawnBy(add(g, '작은 방열판 핀 ' + (i + 1), 'box', back(TEC_T + 0.4, 2.6), yc + (rot ? -2.0 + i * 0.5 : 0), rot ? 0 : -2.0 + i * 0.5, 2.6, ...yz(4.5, 0.1), C.cold));
  real(add(g, '작은 팬 40×40×10 (12V 2선)', 'box', back(TEC_T + 3.0, 1.0), yc, 0, 1.0, 4, 4, '#495057', { dim: '작은 팬 4×4×1 · 12V 2선' }), 'fan_kit_small', [4, 1, 4], side > 0 ? neg(Z) : Z, inn);
  /* 앵글: 큰 방열판의 위아래를 받쳐요. rot이면 핀과 나란해서 10cm 그대로, 아니면 핀 끝을 비우게 양 모서리 2cm만. */
  const half = rot ? 5 : 4.75, len = rot ? 10 : 2;
  [[-1, '아래'], [1, '위']].forEach(([s, w]) => (rot ? [[0, '']] : [[-4, ' 뒤'], [4, ' 앞']]).forEach(([z, e]) => {
    const y0 = yc + s * half;
    add(g, 'ㄴ자 앵글 ' + w + e + ' (벽에 볼트 + 넓은 와셔)', 'box', face + side * 0.075, y0 + s * 1.0, z, 0.15, 2.0, len, C.alu, w === '아래' && z <= 0 ? { dim: `알루미늄 ㄴ자 앵글 약 2×2×${len} (제안)` } : {});
    add(g, 'ㄴ자 앵글 ' + w + e + ' (방열판 받침)', 'box', face + side * 1.075, y0 + s * 0.075, z, 1.85, 0.15, len, C.alu);
  }));
}
p = '4 제습 키트 JK-A-CH1 (작은 방열판 = 차가운 면 안 · 핀 세로)';
const yk4 = yA(69);
kitJK(p, yk4, 1, '차가움 · 안', '뜨거움 · 밖');

/* 차가운 바닥판(x 38.3 ~ 38.7)을 타고 내린 물은 물받이(x 37.6까지)를 벗어나요 → 비스듬한 필름이 받아서 물받이 턱 안쪽에 떨어뜨려요. */
add(p, '필름 처마 (벽 구멍 아래 → 물받이 턱 안쪽)', 'box', WT - 0.17, yk4 - 4.12, 0, 2.2, 0.1, 7.6, C.water, { rz: 37, dim: '필름 처마 2.2×7.6 · 37°' });

/* 핀 통로: 핀을 바로 둘러싼 좁은 굴뚝. 작은 팬이 핀 왼쪽을 막으니 우드락은 앞, 뒤와 팬 위쪽만 있으면 돼요. 위와 아래는 늘 열려 있어요.
   작은 팬 켬: 왼쪽의 넓은 챔버에서 빨아 핀을 지나 위아래로. 작은 팬 끔: 챔버의 내려가는 바람과 차가워 무거워진 공기가 같은 쪽(아래)으로 핀 사이를 지나요. */
p = '4-1 제습 통로 (우드락 5T · 핀만 감싼 좁은 굴뚝 · 위아래 열림)';
const du0 = yk4 - 2.5, du1 = 65.5, duX0 = WT - 2.3;                 // 아래 끝 · 위 끝(프리필터 틀에서 2cm) · 핀 왼쪽 면
zone(p, '제습 통로', duX0, du0, -2.1, WT, du1, 2.1, '#d0ebff', 0.16, { dim: `핀 통로 안쪽 2.3×4.2×${f(du1 - du0)} · 위아래 열림` });
[[-1, '뒤'], [1, '앞']].forEach(([k, w]) => add(p, '통로 판 ' + w, 'box', WT - 1.15, (du0 + du1) / 2, k * 2.35, 2.3, du1 - du0, 0.5, C.wood, { op: 0.75, ...(k > 0 ? { dim: `통로 옆판 2.3×${f(du1 - du0)} · 우드락 5T` } : {}) }));
add(p, '통로 판 왼쪽 (작은 팬 위)', 'box', duX0 - 0.25, (yk4 + 2.05 + du1) / 2, 0, 0.5, du1 - yk4 - 2.05, 5.2, C.wood, { op: 0.75, dim: `통로 왼판 5.2×${f(du1 - yk4 - 2.05)} · 우드락 5T` });

/* 제습 키트의 큰 방열판이 위로 내보내는 더운 바람이 바로 위 외기 문(오른쪽으로 열림)으로 빨려 들지 않게 옆으로 돌려요. */
p = '4-2 더운 바람 가림판 (우드락 5T · 벽 밖)';
add(p, '가림판', 'box', WT + WALL_T + 3, yk4 + 8.5, 0, 6, 0.5, 12, C.wood, { op: 0.8, dim: '가림판 6×12 · 우드락 5T' });
[[-1, '뒤'], [1, '앞']].forEach(([k, w]) => add(p, '가림판 받침 ' + w, 'box', WT + WALL_T + 1.5, yk4 + 7.5, k * 5.75, 3, 1.5, 0.5, C.wood));

p = '5 막이판 서랍 (5° · 제습 통로 아래 · 앞쪽으로 배수)';
const T5 = Math.tan(rad(5));
const dz0 = -z0 + 3.5, dz1 = z0, dL = dz1 - dz0, dzc = (dz0 + dz1) / 2, dyc = yA(62.5);
const yAt = z => dyc - T5 * (z - dzc);
add(p, '물받이 판', 'box', xR(32.8), dyc, dzc, 13.6, 0.4, dL, '#ced4da', { rx: 5, dim: `서랍 13.6×${f(dL)} · 5°` });
add(p, '옆 턱 (왼쪽)', 'box', xR(26.2), dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '옆 턱 (오른쪽)', 'box', xR(39.4), dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '뒤 턱', 'box', xR(32.8), yAt(dz0) + 0.8, dz0, 13.6, 1.2, 0.4, '#ced4da');
add(p, '막이판 (물방울 차단)', 'box', xR(27), dyc + 3, dzc, 0.4, 5, dL - 1, '#adb5bd', { rx: 5 });
add(p, '앞판 + 손잡이', 'box', xR(32.8), yAt(dz1) + 0.4, z0 + 0.25, 14.6, 3.5, 0.5, '#ced4da');
/* 판 끝이 앞판에 바로 닿고, 구멍 바닥이 판 윗면보다 낮아서 물이 고이지 않아요. 필름 한 장을 앞판 앞면까지 이어 깔아요. */
add(p, '배수 니플 (가장 낮은 앞 구석)', 'cyl', xR(38.2), yAt(dz1) + 0.1, z0 + 1.3, 0.8, 2.4, 0.8, C.water, { rx: 90 });
p = '5-1 서랍 레일 · 기둥';
add(p, '레일 (오른쪽 벽)', 'box', xR(39.7), dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
add(p, '레일 (왼쪽)', 'box', xR(26.6), dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
[-z0 + 5, z0 - 2.5].forEach((z, i) => {
  const top = yAt(z) - 0.7;
  add(p, '받침 기둥 ' + (i + 1), 'box', xR(26.6), (yF1 + top) / 2, z, 0.8, top - yF1, 0.8, C.rail, i === 0 ? { dim: '기둥 0.8×0.8' } : {});
});

/* 응결수 병은 계단(28)과 RC522(18) · LCD1602 #3 앞을 비우려고 앞쪽 바깥에 둬요. 호스는 끝까지 내려가기만 해요.
   병에는 처음에 물을 3cm 넣고 호스 끝을 1.2cm 담가요 → 상류 챔버가 낮은 기압으로 병 쪽 공기를 빨지 못해요. */
p = '6 응결수 병 500ml + 호스 + 쟁반';
const nz = z0 + 2.5, ny = yAt(dz1) + 0.1, bX = WT + 12, bZ = z0 + 5, trayT = 0.5, btY = yDesk + trayT;
cord(p, '배수 호스 (계속 내리막)', [[xR(38.2), ny, nz], [bX, 30, bZ], [bX, btY + 1.8, bZ]], 0.9, C.water, { c: '#c3d3dc', t: 0.45, f: 6 });
real(add(p, '생수병 500ml', 'cyl', bX, btY + 10, bZ, 6.5, 20, 6.5, C.bottle, { op: 0.55, dim: '500ml 병 Ø6.5×21' }), 'bottle', [6.5, 21.2, 6.5], X, Y, [0, 0.6, 0]);
add(p, '처음 넣는 물 3cm (물 막음)', 'cyl', bX, btY + 1.5, bZ, 6.1, 3, 6.1, C.water, { op: 0.5 });
drawnBy(add(p, '뚜껑 (호스 구멍 + 공기 구멍)', 'cyl', bX, btY + 20.6, bZ, 3, 1.2, 3, '#4dabf7'));
tray(p, '받침 쟁반', bX, yDesk, bZ, 8, 8, 2, trayT, C.tray, '받침 쟁반 8×8×2');

p = '7 재가열 키트 JK-A-CH1 (뒤집어 설치 · 핀 가로 · 큰 방열판 = 뜨거운 면 안 · 최대 30%)';
const yk7 = yA(53);
kitJK(p, yk7, -1, '차가움 · 밖', '뜨거움 · 안', true);
/* 벽 밖 작은 방열판에 맺힌 이슬이 바로 아래 바깥문 서보 · LCD1602 #3 · RC522로 떨어지지 않게 받는 접시 */
tray(p, '이슬 받이', WT + WALL_T + 2.25, yk7 - 4.5, 0, 4.5, 8, 1, 0.5, C.tray, '이슬 받이 4.5×8×1 · 우드락 + 필름');

/* ---------- 9 가습실 ----------
   물이 새면 바로 아래가 P12 Pro #1과 HEPA라서 물받이를 두 겹으로 둬요. 안쪽 물받이 하나가 물통이 찰랑찰랑할 때의 물을 다 받고,
   바깥 물받이는 안쪽 물받이가 샐 때를 대비해요. 그래서 벽을 뚫고 나가는 넘침 호스와 병은 없어요.
   쌓는 순서(아래 → 위): 팬 판 받침 띠 → 팬 판 → 다리판 2장 → 받침판(바깥 물받이) → 안쪽 물받이 → 가습실 받침 띠 → 가습실 → 물 트레이.
   다리판이 팬 판의 앞뒤 테두리 위에 서서, 얇은 팬 판 가운데는 누르지 않아요. */
p = '9 가습실 (기화식 · 심지 8장 · 물받이 2겹)';
const hx0 = 1.5, hx1 = 15, hy0 = yA(57), hy1 = yA(69), hz = z0 - 1;       // y 49 ~ 61
zone(p, '가습실 벽', hx0, hy0, -hz, hx1, hy1, hz, '#a8dcc6', 0.12, { dim: `가습실 13.5×${2 * hz}×12 · 우드락 5T` });
const WATER = 1.5;                                   // 채움 선까지 물 깊이
const hyF = hy0 + 0.5, wL = hyF + 0.1 + WATER, htx = 9.3;      // 가습실 바닥 윗면 49.5 · 채움 선 51.1 · 통 턱 51.7
real(add(p, '물 트레이 (이음매 없는 플라스틱 통)', 'box', htx, hyF + 1.1, 0, 10.2, 2.2, 14.5, '#a8dcc6', { op: 0.5, dim: '물 트레이 10.2×14.5×2.2 · 이음매 없는 통' }), 'tub', [10.2, 2.2, 14.5]);
add(p, '물 (채움 선까지 깊이 1.5)', 'box', htx, hyF + 0.1 + WATER / 2, 0, 9.8, WATER, 14.1, C.water, { op: 0.35, dim: `물 깊이 ${WATER} · 채움 선 y ${f(wL)}` });
ring(p, '채움 선 (빨간 테이프)', htx, wL, 0, 10.3, 14.6, 0.05, 0.15, C.stop);
/* 가습실 앞판의 확인 창: 정면에서 물 높이와 채움 선, 첫 번째 심지가 보여요. 필름은 가습실 안쪽 면에 붙여요. */
add(p, '확인 창 필름 (가습실 앞판 · 0.2mm)', 'box', 5.75, hy0 + 6, hz - 0.02, 7 + 1.2, 10 + 0.8, 0.02, '#74c0fc', { op: 0.08, dim: '확인 창 7×10 · 물 높이가 보임' });
/* 심지 8장은 바람(가습실 팬 → 가습실 문)과 나란히 · 1.7 간격 → 사이 틈 0.9로 바람이 지나가요. 앞쪽 1.1은 물 붓는 자리로 비워요.
   1장 = 10cm로 자른 순면 가습기 필터(지름 0.8) 4개를 세우고 부직포를 감은 것 */
for (let i = 0; i < 8; i++) real(add(p, '심지 ' + (i + 1), 'box', htx, hyF + 5.2, 5.5 - 1.7 * i, 9.6, 10, 0.8, C.water, i === 0 ? { dim: '심지 9.6×10×0.8 · 8장 · 순면 필터 4개 + 부직포 · 바람과 나란히' } : {}), 'wick', [9.6, 10, 0.8]);
const lgY0 = yD1 + 0.5, wtY1 = hy0 - 2.8, wtY0 = wtY1 - 1, lgH = wtY0 - lgY0;     // 다리 35.5 ~ 45.2 · 받침판 45.2 ~ 46.2 · 바깥 턱 위 47.7
const inY = wtY1 + 0.8, inX = 8.3, inW = 14.2;                                   // 안쪽 물받이 바닥 윗면 47 · 턱 위 48.9 · 왼쪽 0.5는 S13 자리
[[-1, '뒤'], [1, '앞']].forEach(([s, w], i) => add(p, `팬 판 받침 띠 ${w} (팬 판 아래 · 우드락 5T 2겹)`, 'box', WB / 2, yD1 - 0.5, s * (z0 - 0.75), WB - 0.4, 1, 1.5, C.wood, i ? { dim: `팬 판 받침 띠 ${f(WB - 0.4)}×1.5 · 5T 2겹` } : {}));
[[-1, '뒤 (아래에 팬 선 홈 2×1)'], [1, '앞']].forEach(([s, w], i) => add(p, `다리판 ${w} · 우드락 5T 2겹`, 'box', 8, lgY0 + lgH / 2, s * 8.7, 14, lgH, 1, C.wood, i ? { dim: `다리판 14×${f(lgH)} · 5T 2겹` } : {}));
add(p, '다리 가로대 (흔들림 막이 · 우드락 5T 2겹)', 'box', 0.7, wtY0 - 2.5, 0, 1, 5, 16.4, C.wood, { dim: '가로대 16.4×5 · 5T 2겹' });
add(p, '받침판 = 바깥 물받이 (우드락 5T 2겹 + 필름 한 장)', 'box', 8.1, wtY0 + 0.5, 0, 15.8, 1, 19.6, C.wood, { dim: '바깥 물받이 15.8×19.6 · 턱 1.5 · 필름 한 장' });
ring(p, '물받이 턱', 8.1, wtY1 + 0.75, 0, 15.8, 19.6, 0.5, 1.5, C.wood);
/* 안쪽 물받이: 필름 한 장을 접어 이음매 없이 깔아요. 안쪽 13.2×17.4×1.9에서 받침 띠를 빼면 약 370mL → 물통에 담길 수 있는 물(약 290mL)보다 많아요 (계산).
   꼬치 2개로 0.3 띄워서, 안쪽이 새면 물이 그 밑으로 퍼져 왼쪽의 물 센서(S13)에 닿아요. */
[-6, 6].forEach((z, i) => add(p, `안쪽 물받이 굄대 ${i + 1} (꼬치 Ø3mm)`, 'cyl', inX, wtY1 + 0.15, z, 0.3, inW - 0.4, 0.3, '#e8c98a', { rz: 90 }));
add(p, '안쪽 물받이 바닥 (우드락 5T + 필름 한 장)', 'box', inX, inY - 0.25, 0, inW, 0.5, 18.4, C.tray, { dim: `안쪽 물받이 ${f(inW)}×18.4 · 턱 1.9 · 약 370mL (계산)` });
ring(p, '안쪽 물받이 턱', inX, inY + 0.95, 0, inW, 18.4, 0.5, 1.9, C.tray, { op: 0.8 });
/* 바닥 구멍: 통이 새거나 물을 흘려도 가습실에 고이지 않고 바로 안쪽 물받이로 내려가요. */
[[6, -7.9], [11, -7.9], [6, 7.9], [11, 7.9]].forEach(([x, z], i) => add(p, `바닥 구멍 ${i + 1} (Ø1)`, 'cyl', x, hy0 + 0.25, z, 1, 0.52, 1, '#212529', i ? {} : { dim: '가습실 바닥 구멍 Ø1 ×4 → 물받이' }));
[3, 13].forEach((x, i) => add(p, `가습실 받침 띠 ${i + 1} (우드락 5T 4겹)`, 'box', x, inY + 1, 0, 1, 2, 17, C.wood, i ? {} : { dim: '가습실 받침 띠 17×1 · 5T 4겹' }));
p = '8 가습실 문 (위쪽 경첩 · 바깥으로 열림 · 공기 유도판 · 서보 D30)';
const dHinge = [15.5, yA(67.0)], dOpen = 40, dLen = 10, dr = rad(dOpen);
add(p, '문판 (열림 40°)', 'box', dHinge[0] + (dLen / 2) * Math.sin(dr), dHinge[1] - (dLen / 2) * Math.cos(dr), 0, 0.5, dLen, 12, C.door, { rz: dOpen, dim: '문 12×10 · 위쪽 경첩 · 열림 40°' });
add(p, '문틀 턱 (위 · 안쪽)', 'box', 14.7, yA(66.3), 0, 0.4, 0.6, 10.6, C.stop);
add(p, '문틀 턱 (아래 · 안쪽)', 'box', 14.7, yA(57.7), 0, 0.4, 0.6, 10.6, C.stop);
[-5.3, 5.3].forEach((z, i) => add(p, '문틀 턱 (옆 ' + (i + 1) + ' · 안쪽)', 'box', 14.7, yA(62), z, 0.4, 8, 0.6, C.stop));
/* 문이 닫히면 가습실 공기가 새지 않게 구멍 둘레에 스펀지 띠를 둘러요. 문이 닫힌 동안에는 12V 팬도 꺼요. */
[-5.2, 5.2].forEach((z, i) => add(p, `스펀지 띠 옆 ${i + 1}`, 'box', 15.1, yA(62), z, 0.2, 8, 0.6, C.gasket));
[yA(66.3), yA(57.9)].forEach((y, i) => add(p, `스펀지 띠 ${i ? '아래' : '위'}`, 'box', 15.1, y, 0, 0.2, 0.6, 11, C.gasket, i ? {} : { dim: '스펀지 띠 폭 0.6 · 문 구멍 둘레' }));
real(add(p, '서보 SG90 (경첩 축)', 'box', dHinge[0], dHinge[1] + 0.5, -7.45, 1.2, 2.3, 2.9, C.sg90), 'sg90', SZ.sg90, neg(Y), Z);   // 축이 경첩 줄에 오고 혼은 문판을 따라 아래로
/* 팬 아래끝(y 52)이 물 트레이 턱(51.7)보다 높아서 통이 넘쳐도 안 젖어요. 뒤로 1.5 띄워 팬 구멍(40cm²)만큼 공기가 들어와요. */
p = '10 가습실 12V 팬 (80×80×20 · 0.2A · 2선 · 문이 열릴 때만)';
real(add(p, '12V 팬 80×80×20', 'box', 2.5, 56, 0, 2, 8, 8, '#1f5fb0', { dim: '12V 팬 80×80×20 · 0.2A · 2선 (빨강 + · 검정 −)' }), 'fan_axial', [8, 2, 8], Z, neg(X));
drawnBy(add(p, '날개', 'cyl', 2.5, 56, 0, 7.2, 2.1, 7.2, '#5fa0e8', { rz: 90 }));

/* 물 채우는 구멍: 상단을 들어내지 않고 정면에서 뚜껑만 열어 생수병으로 부어요. 물길이 심지 앞 빈자리로 물을 보내요.
   물길은 가습실 앞벽에만 붙고 상단 앞판과는 0.2 떨어져서, 상단을 위로 들 때 안 걸려요. 상류 챔버가 낮은 기압이라 뚜껑은 안쪽으로 눌려 닫혀요.
   하루를 마치고 남은 물은 이 구멍으로 호스를 넣어 책상 위 빈 병으로 빼요 (물통이 책상보다 50cm 높아서 저절로 흘러요). */
p = '11 물 채우는 구멍 (정면 · 뚜껑 · 물길)';
const FILL = { x0: 10.2, x1: 14.2, y0: 53.5, y1: 56.5 }, fx = (FILL.x0 + FILL.x1) / 2, fy = (FILL.y0 + FILL.y1) / 2;
{
  const a = [6.5, 51.95], b = [z0 - 0.2, 53.7], L = Math.hypot(b[0] - a[0], b[1] - a[1]), t = deg(Math.atan2(b[1] - a[1], b[0] - a[0])), zc = (a[0] + b[0]) / 2, yc = (a[1] + b[1]) / 2;
  add(p, '물길 바닥 (우드락 5T 반으로 깎음 + 필름)', 'box', fx, yc, zc, 3.6, 0.2, L, C.tray, { rx: -t, dim: `물길 3.6×${f(L)} · ${Math.round(t)}°` });
  [-1.7, 1.7].forEach((dx, i) => add(p, `물길 옆 턱 ${i + 1}`, 'box', fx + dx, yc + 0.5, zc, 0.2, 0.8, L, C.tray, { rx: -t }));
  add(p, '뚜껑 (우드락 5T + 스펀지 띠)', 'box', fx, fy, z0 + 0.45, 5.4, 4.4, 0.5, '#ffe066', { badge: '물 채우는 구멍', dim: '구멍 4×3 · 뚜껑 5.4×4.4' });
  real(add(p, '뚜껑 손잡이', 'box', fx, fy, z0 + 1.1, 2.4, 0.6, 0.8, C.servo), 'handle', [2.4, 0.8, 0.6], X, Z);
}

/* ---------- 12 팬 판 · 14 HEPA ----------
   HEPA는 분배 공간 아래 한 장뿐이에요. 분배 공간 위에 있는 것은 P12 Pro 2개를 얹은 팬 판이에요. */
p = '12 팬 판 · P12 Pro ×2';
add(p, '팬 판 (우드락 5T)', 'box', WB / 2, yD1 + 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#d5d9de', { dim: `팬 판 ${f(WB - 0.4)}×${f(D - 0.4)}` });
[WB / 2 - 6, WB / 2 + 6].forEach((x, i) => {
  real(add(p, 'P12 Pro ' + (i + 1), 'box', x, yD1 + hFan / 2, 0, 12, hFan, 12, '#1f5fb0', i === 0 ? { badge: '챔버 팬 P12 Pro ×2', dim: 'P12 Pro 12×12×2.5 · 두 개가 가로 24 · 프레임 가장자리를 틀에 얹어 고정' } : {}), 'fan_120', [12, hFan, 12]);
  drawnBy(add(p, '날개 ' + (i + 1), 'cyl', x, yD1 + hFan / 2, 0, 11, hFan + 0.1, 11, '#5fa0e8'));
});
p = '14 HEPA 1장 (주름형 · H12 표기 · 위아래 틀로 고정)';
ring(p, '아래 틀', WB / 2, yB1 + 0.25, 0, WB, D, 1, 0.5, C.wood);
real(add(p, 'HEPA 필터 (주름형)', 'box', WB / 2, yB1 + 1, 0, WB - 1, 1, D - 1, '#9b7fd4', { badge: 'HEPA (1장)', dim: `HEPA 층 ${WB}×${D}×2 · 주름형 (두께 실측)` }), 'hepa', [WB - 1, 1, D - 1]);
ring(p, '위 틀 + 패킹', WB / 2, yH1 - 0.25, 0, WB, D, 1, 0.5, C.wood);

/* ---------- 15 ~ 17 문과 리턴 플랩 ---------- */
p = '15 안쪽 자동문 (청정 구역 쪽으로 · 서보 SF006C D28)';
const dH = WALK.h, dW = WALK.w, dZ = -2, dY = yB0 + WALK.sill + (dH - WALK.sill) / 2;   // 구멍 높이 · 폭 · 경첩 z · 지나는 자리 가운데 높이
walkDoor(p, WB, dZ, yB0);
// SF006C: 32.5×16.3×27.3mm (판매처 규격 · 실물 확인 필요)
real(add(p, '서보', 'box', WB - 1.2, yB0 + dH + 1.75, dZ + 1, 1.63, 2.73, 3.25, C.servo, { dim: 'SF006C 3.3×1.6×2.7 (실물 확인 필요)' }), 'sf006c', SZ.sf, neg(Z), neg(Y));   // 축은 아래(문 쪽), 경첩 가까이

/* 리턴 플랩: 가운데에서 3mm 치우친 축 + C 쪽 스토퍼.
   닫힘은 B 기압이 넓은 쪽(왼쪽)을 스토퍼로 누르고, 열림은 넓은 쪽이 B로 · 좁은 쪽이 C로 돌아 바람 힘이 거의 지워져요.
   바닥판 5T 아래에 문틀을 매달아 SG90이 바닥 밑에 들어가요. 구멍은 앞 2개 · 뒤 1개로 나눴어요 (계산: tools/return_flap.py).
   3D에는 닫힘 · 반 열림 · 열림을 하나씩 보여 줘요 (실제로는 같은 부품 3개). */
p = '16 B 바닥 + 리턴 플랩 ×3 (치우친 축 · 아래 스토퍼 · 서보 D27 · D38 · D39)';
const FL = { w: 6, d: 5, off: 0.3, gap: 0.1, t: 0.5, at: [[1.5, 4], [12, 4], [7.5, -6]], yAx: 6.8, wall: 0.5, lip: 0.4, deg: [0, 45, 70] };   // at = 구멍 왼쪽 · 뒤쪽 모서리 (x, z)
const yU = yB0 - 0.5;                                                          // 바닥판 아랫면
const slab = (name, x0, x1, za, zb, extra) => add(p, name, 'box', (x0 + x1) / 2, yB0 - 0.25, (za + zb) / 2, x1 - x0, 0.5, zb - za, '#e9e4d6', Object.assign({ op: 0.75 }, extra || {}));
{
  // 바닥판은 한 장이에요. 구멍 3개를 그리려고 3D에서만 조각으로 나눴어요.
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
  const k = i + 1, ax = hx + FL.w / 2 + FL.off, t = rad(FL.deg[i]);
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
  // 플랩: 구멍보다 사방 1mm 작게 · 축에서 넓은 쪽 3.2 · 좁은 쪽 2.6
  add(p, `플랩 ${k} (${['닫힘', '반 열림 45°', '열림 70°'][i]})`, 'box', ax - FL.off * Math.cos(t), FL.yAx + FL.off * Math.sin(t), fzc, FL.w - 2 * FL.gap, FL.t, FL.d - 2 * FL.gap, C.door,
    { rz: -FL.deg[i], dim: `플랩 ${f(FL.w - 0.2)}×${f(FL.d - 0.2)} · ${['닫힘', '반 열림', '열림'][i]}` });
  add(p, `축 ${k} (꼬치 Ø3mm · 가운데에서 3mm)`, 'cyl', ax, FL.yAx, (hz - 0.7 + hz1 + 0.5) / 2, 0.3, FL.d + 1.2, 0.3, '#212529', { rx: 90 });
  // SG90: 약 22.2×11.8×31mm · 축이 앞(z+)을 보게 눕혀 바닥 밑면에 붙임 (판과 1mm 틈은 양면테이프).
  // 몸통 앞면 → 혼 끝 0.6 → 뒤 문틀까지 0.1. 혼의 긴 팔은 바닥판(축에서 0.7)에 닿아서 잘라요
  real(add(p, `서보 ${k} SG90 (바닥 밑)`, 'box', ax + 0.5, FL.yAx, hz - 2.45, 2.3, 1.2, 2.5, C.sg90, { badge: `서보 ${k} (${['D27', 'D38', 'D39'][i]})`, ...(i === 0 ? { dim: 'SG90 (바닥 밑 · 축과 일직선)' } : {}) }), 'sg90_cut', SZ.sg90, neg(X), Z, [0, 0, 0.16]);
  drawnBy(add(p, `서보 ${k} 귀`, 'box', ax + 0.5, FL.yAx, hz - 1.9, 3.2, 1.2, 0.25, C.sg90));
  add(p, `서보 ${k} 혼`, 'cyl', ax, FL.yAx, hz - 0.9, 1.2, 0.6, 1.2, '#f8f9fa', { rx: 90, ...(i === 0 ? { dim: '혼 · 팔은 중심에서 0.6까지 자름' } : {}) });
});

p = '17 바깥문 (에어샤워실 쪽으로 · 서보 SF006C D29)';
walkDoor(p, WT, dZ, yB0);
real(add(p, '서보', 'box', WT - 1.2, yB0 + dH + 1.75, dZ + 1, 1.63, 2.73, 3.25, C.servo, { dim: 'SF006C 3.3×1.6×2.7 (실물 확인 필요)' }), 'sf006c', SZ.sf, neg(Z), neg(Y));   // 축은 아래(문 쪽), 경첩 가까이
/* ---------- 조작부 ----------
   나가기 카드, 버튼, 터치 센서는 에어샤워실 바닥 아래 빈 공간의 정면 한 줄에 모아요. 선은 우드락 뒤 빈 공간을 지나 뒷벽 구멍으로 나가요.
   들어가기 카드는 바깥문 옆 바깥면, LCD1602 #3 바로 아래 0.5cm에 대요. 그 아래는 앞 배기 그릴이에요. 안쪽 문 옆의 LCD #2와 모형 RC522처럼 짝이에요. */
const zCt = z0 + 0.15, yCt = 4;                                                  // 부품 뒷면 · 가운데 높이
real(add('18 RFID 들어가기 (바깥문 옆 바깥면 · LCD1602 #3 바로 아래)', 'RFID RC522 #1', 'box', WT + 0.3, yB0 + 16.6 - SZ.lcd[1] / 2 - 0.5 - 3, z0 - SZ.lcd[0] / 2, 0.5, 6, 4, C.pm, { badge: 'RFID 들어가기', dim: 'RFID 6×4' }), 'rc522', SZ.rfid, Y, Z);
real(add('18-2 RFID 나가기 (조작부 왼쪽 끝)', 'RFID RC522 #2', 'box', 27.5, yCt, zCt + 0.25, 4, 6, 0.5, C.pm, { badge: 'RFID 나가기', dim: 'RFID 6×4' }), 'rc522', SZ.rfid, Y, neg(X));
/* 안쪽 문이 있는 칸막이의 모형: 안에서 나갈 때 카드를 대는 자리와 안내 화면을 보여 줘요. 실제로 읽는 것은 조작부의 #2 */
const yMk = yB0 + 10;                                                            // 모형 RC522 가운데 18 (15 ~ 21)
real(add('18-3 RFID 모형 (안쪽 문 옆 · 안쪽 면 · 선 없음)', 'RFID RC522 모형', 'box', WB - 0.3, yMk, 7.8, 0.5, 6, 4, C.pm, { badge: 'RFID 모형', dim: 'RFID 6×4 · 모형' }), 'rc522', SZ.rfid, Y, neg(Z));
p = '24-2 조작부 선 구멍 (D 바닥 아래 뒷벽)';
add(p, '선 구멍 3×2', 'box', 34, 2.5, -z0 - 0.15, 3, 2, 0.32, '#343a40', { dim: '선 구멍 3×2 · 스펀지로 막음' });
p = '24-3 RC522 이음 선 구멍 (D 바닥 아래 오른벽)';
add(p, '선 구멍 2×1', 'box', WT + 0.15, 4, 5.2, 0.32, 1, 2, '#343a40', { dim: '선 구멍 2×1 · RC522 #1에서 #2로 가는 6가닥' });   // 앞 그릴(z 5.7부터)과 S14(z 4.7까지) 사이로 내려와요
p = '26 문 안내 LCD1602 (#2 나가기 · #3 들어가기)';
const [LCD_W, LCD_H, LCD_T] = SZ.lcd;   // LCD1602 + I2C 백팩 (두께는 백팩까지 · 실물 확인 필요)
// #2는 모형 RC522와 같은 칸막이 면, 바로 위 1.3cm. 안쪽 문(z 3까지)과 문 서보보다 앞이에요. #3은 바깥문 옆 바깥면이에요
real(add(p, 'LCD1602 #2 (나가기 · 모형 RFID 바로 위 · 안쪽 문 칸막이)', 'box', WB - LCD_T / 2, yMk + 3 + 1.3 + LCD_H / 2, z0 - 0.2 - LCD_W / 2, LCD_T, LCD_H, LCD_W, '#1c7ed6', { badge: 'LCD 나가기', dim: 'LCD1602 8×3.6 (확인 필요) · D47 · D48' }), 'lcd1602', SZ.lcd, Z, Y);
/* 정면: 하단 · 중단 · 상단 앞판을 모두 테두리만 남기고 안쪽 면에 투명 필름을 붙여요. 우드락은 테두리와 가운데 살, 서랍 구멍 둘레, 조작부에만 남아요.
   L1의 살은 B 바닥(y 7.5 ~ 8)과 칸막이(x 24)가 앞판에 붙는 자리예요. T1의 넓은 살은 막이판 서랍과 물 채우는 구멍을 잡아 줘요. */
p = '29 정면 (투명 필름 + 우드락 테두리)';
const LAP = 0.8, zFr = z0 + 0.04;                                                // 필름이 테두리에 겹치는 폭
const dSlot = [xR(32.8) - 6.8, yAt(dz1) - 0.9, xR(32.8) + 6.8, yAt(dz1) + 1.7];  // 막이판 서랍 구멍 (앞판 14.6×3.5보다 작게)
const FRONT = [
  { id: 'L1', y0: 0, y1: yB1, win: [['청정 구역', 2, 9, 23, 26.5], ['하부 리턴', 2, 1.5, 23, 7], ['에어샤워실', 25, 9, 36.5, 26.5]], cutout: [WB, 0, WT, yB0] },
  { id: 'M1', y0: yB1, y1: yF1, win: [['분배 공간', 2, 29.5, 23, 36], ['중단 오른쪽', 25, 29.5, 36.5, 36]] },
  { id: 'T1', y0: yF1, y1: yA1, win: [['가습실 아래', 2, 39.5, 22, 52.5], ['가습실 옆', 2, 52.5, 9.2, 57.5], ['가습실 위', 2, 57.5, 22, 65.5], ['재가열', 24, 39.5, 36.5, 51.3], ['제습', 24, 57.5, 36.5, 65.5]],
    hole: [[0.5, yA1 - 5, WT - 0.5, yA1 - 3], dSlot, [FILL.x0, FILL.y0, FILL.x1, FILL.y1]] }
];
FRONT.forEach(b => {
  const holes = [...b.win.map(w => w.slice(1)), ...(b.hole || []), ...(b.cutout ? [b.cutout] : [])];
  plateTiles(0, b.y0, WT, b.y1, holes).forEach(([x0, y0, x1, y1], i) =>
    add(p, `${b.id} 앞판 조각 ${i + 1}`, 'box', (x0 + x1) / 2, (y0 + y1) / 2, zFr, x1 - x0, y1 - y0, 0.08, '#f1e9d6', { op: 0.16, tile: 1 }));
  b.win.forEach(([n, x0, y0, x1, y1], i) => add(p, `투명 필름 · ${n} (0.2mm)`, 'box', (x0 + x1) / 2, (y0 + y1) / 2, z0 - 0.02, x1 - x0 + 2 * LAP, y1 - y0 + 2 * LAP, 0.02, '#74c0fc',
    Object.assign({ op: 0.08, tile: 1 }, b.id === 'L1' && !i ? { badge: '정면 투명 필름' } : {}, { dim: `${n} 창 ${f(x1 - x0)}×${f(y1 - y0)}` })));
});
add(p, '조작부 우드락 (에어샤워실 바닥 아래 정면)', 'box', WB + WD / 2, yB0 / 2, zFr, WD, yB0, 0.08, '#f1f3f5', { op: 0.45, badge: '조작부', dim: `조작부 ${WD}×${yB0} · 우드락 5T` });
p = '26 문 안내 LCD1602 (#2 나가기 · #3 들어가기)';
real(add(p, 'LCD1602 #3 (들어가기 · 바깥문 옆 오른쪽 바깥)', 'box', WT + LCD_T / 2, yB0 + 16.6, z0 - LCD_W / 2, LCD_T, LCD_H, LCD_W, '#1c7ed6', { badge: 'LCD 들어가기', dim: 'LCD1602 8×3.6 (확인 필요) · D31 · D32' }), 'lcd1602', SZ.lcd, neg(Z), Y);

/* ---------- 31 비상 정지 시연 버튼 · 32 황색등 · 33 터치 센서 · 34 부저 ----------
   누를 수 있는 버튼은 조작부 1개뿐이고, 안쪽 2개는 실제 에어샤워의 버튼 자리를 보여 주는 모형이에요 (선 없음).
   에어샤워실 안: 안쪽 문 자유단 옆, 초음파 S10(y 13까지)보다 위. 노즐 바람과 바깥문이 도는 자리(x 33부터) 밖이에요.
   청정 구역 안: 모형 RFID(y 15부터) 바로 아래. 안쪽 문이 도는 자리(z 3까지)보다 앞이에요. */
const SB = { w: 3, h: 2.2, t: 0.8, cap: 1.3, capH: 0.7, y: yB0 + 10.2 };   // YFROBOT Sensor Module A2 (사진 비율로 본 추정 · 실물 확인 필요). t = 기판부터 스위치 몸통까지
p = '31 비상 정지 시연 버튼 (조작부 · 누를 수 있음 · D33)';
real(add(p, 'YFROBOT 빨간 버튼 기판 (Sensor Module A2)', 'box', 32.1, yCt, zCt + SB.t / 2, SB.h, SB.w, SB.t, '#1864ab', { badge: '비상 정지 버튼', dim: '버튼 기판 3×2.2 (추정) · D33' }), 'button_a2', SZ.btn, Y, Z, [0, 0, SB.capH / 2]);
drawnBy(add(p, '빨간 누름 단추', 'cyl', 32.1, yCt + 0.3, zCt + SB.t + SB.capH / 2, SB.cap, SB.capH, SB.cap, C.stop, { rx: 90 }));
p = '31-2 비상 정지 버튼 모형 (에어샤워실 안 · 안쪽 문 옆 · 선 없음)';
real(add(p, 'YFROBOT 빨간 버튼 기판 (Sensor Module A2)', 'box', WB + 0.1 + SB.t / 2, SB.y, 8, SB.t, SB.w, SB.h, '#1864ab', { badge: '버튼 모형 (에어샤워실)', dim: '버튼 기판 3×2.2 (추정) · 모형' }), 'button_a2', SZ.btn, Y, X, [SB.capH / 2, 0, 0]);
drawnBy(add(p, '빨간 누름 단추', 'cyl', WB + 0.1 + SB.t + SB.capH / 2, SB.y + 0.3, 8, SB.cap, SB.capH, SB.cap, C.stop, { rz: 90 }));
p = '31-3 비상 정지 버튼 모형 (청정 구역 안 · 안쪽 문 옆 · 직접 만듦 · 선 없음)';
add(p, '노란 바탕판 (우드락 5T)', 'box', WB - 0.35, yMk - 4.3, 7.8, 0.5, 1.7, 1.7, '#ffd43b', { badge: '버튼 모형 (청정 구역)', dim: '노란 판 1.7×1.7 · 직접 만듦' });
add(p, '빨간 동그라미 (Ø1.1)', 'cyl', WB - 0.75, yMk - 4.3, 7.8, 1.1, 0.3, 1.1, C.stop, { rz: 90 });

/* 황색등은 노광 구역의 노란 조명을 나타내요. 정면에서 불빛이 바로 보이게 뒷벽 위쪽에 붙이고, 조작부의 터치 센서로 켜고 꺼요. */
p = '32 황색등 (청정 구역 뒷벽 · YFROBOT RGBLED Module ×2 · 쉴드 D49 · D4)';
[[6, 'D49'], [18, 'D4']].forEach(([x, pin], i) => real(add(p, `황색등 ${i + 1} (YFROBOT RGBLED Module · ${pin})`, 'box', x, yB1 - 2.4, -z0 + 0.1 + SZ.amber[1] / 2, SZ.amber[0], SZ.amber[2], SZ.amber[1], '#ffb000', { badge: `황색등 ${i + 1}`, dim: `YFROBOT RGBLED 3×2.2 (추정) · ${pin}` }), 'rgbled_yf', SZ.amber, neg(X), Z));
p = '33 터치 센서 (조작부 · 황색등을 켜고 끔 · 쉴드 D37)';
real(add(p, 'SMARTKIT 터치 센서', 'box', 35.5, yCt, zCt + SZ.touch[1] / 2, SZ.touch[2], SZ.touch[0], SZ.touch[1], '#1864ab', { badge: '터치 센서 (황색등)', dim: '터치 센서 2.4×2 (추정) · D37' }), 'touch', SZ.touch, Y, Z);
/* 부저는 "조치" 경보에서만 울려요. 메가가 멈춘 경보도 울려야 해서 라즈베리파이에 이어요. */
p = '34 부저 KY-012 (청정 구역 뒷벽 · 조치 경보 · 파이 GPIO17)';
real(add(p, '액티브 부저 KY-012', 'box', WB / 2, yB1 - 2.4, -z0 + 0.1 + SZ.buz[1] / 2, SZ.buz[0], SZ.buz[2], SZ.buz[1], '#212529', { badge: '부저 (조치 경보)', dim: 'KY-012 1.9×1.5 (추정) · GPIO17' }), 'ky012', SZ.buz, X, Z);

/* ---------- 19 · 20 에어샤워 ----------
   바람은 뒷벽 노즐 구멍에서 나와 바깥문 양옆 벽 아래 그릴로 나가요. 그릴 넓이는 노즐의 약 2.8배.
   앞 그릴 위는 RC522 #1(y 16.3부터)이라 덮개까지 y 15.7에서 끝나요. */
p = '19 에어샤워실 평평한 바닥 + 벽 아래 배기 그릴 2개 (마스크 겉감 한 겹)';
const xs = WB + WD / 2;
add(p, '바닥판 (B 바닥과 같은 높이)', 'box', xs, yB0 - 0.25, 0, WD - 0.4, 0.5, D - 0.4, '#ced4da', { dim: `평평한 바닥 ${f(WD - 0.4)}×${f(D - 0.4)}` });
add(p, '바닥 받침 왼쪽', 'box', WB + 0.7, yB0 - 1, 0, 1, 1, D - 0.4, '#adb5bd');
add(p, '바닥 받침 오른쪽', 'box', WT - 0.7, yB0 - 1, 0, 1, 1, D - 0.4, '#adb5bd');
add(p, '바닥 받침 가운데', 'box', xs, yB0 / 2 - 0.25, -1.4, 1, yB0 - 0.5, D - 3.2, '#adb5bd', { dim: '가운데 받침판 (처짐 막기) · 앞 3cm는 조작부 선 자리' });
[['뒤', -z0 + 0.6, 4, 8, 2], ['앞', 6, 3.4, 7, 1]].forEach(([w, gz, gw, gh, bars]) => {
  add(p, `배기 그릴 ${w} ${f(gw)}×${f(gh)}`, 'box', WT, yB0 + 0.4 + gh / 2, gz + gw / 2, 0.2, gh, gw, '#495057', { dim: `배기 그릴 ${f(gw)}×${f(gh)}`, ...(w === '뒤' ? { badge: '배기 그릴' } : {}) });
  add(p, `그릴 마스크 겉감 ${w}`, 'box', WT + 0.2, yB0 + 0.4 + gh / 2, gz + gw / 2, 0.2, gh + 0.6, gw + 0.6, '#a5d8ff', { op: 0.7 });
  for (let i = 1; i <= bars; i++) add(p, `그릴 살 ${w} ${i} (꼬치 Ø3mm)`, 'cyl', WT - 0.2, yB0 + 0.4 + gh / 2, gz + i * gw / (bars + 1), 0.3, gh, 0.3, '#f8f9fa');
});
/* 바깥문이 x 33까지 들어와서 사람(모형 · 키 7, 폭 4까지)은 안쪽 문 쪽에 서요. 초음파(S10)와 노즐 왼쪽 두 줄이 이 자리를 봐요. */
add(p, '서는 자리 표시', 'box', WB + 2.6, yB0 + 0.05, dZ + dW / 2, 4, 0.1, 4.5, '#ffd43b', { op: 0.8, dim: '서는 자리 4×4.5 · 바깥문이 안 닿는 곳' });

/* 팬 상자: 바깥 → P12 Pro 2.5 → 틈 2 → 필터 틀 0.5 → 틈 2 → 구멍 벽 (모두 7)
   필터는 덴탈 마스크를 펼친 얇은 천 한 장이라, 우드락 5T 한 장으로 만든 테두리에 붙여요.
   필터가 팬 뒤에서 바람을 받으니 필터 틀 앞뒤 이음매를 글루건으로 막아요 (새면 거르지 않은 바람이 그대로 들어감).
   필터를 갈 때는 이 글루건 두 줄만 떼고 바깥 통을 뒤로 빼요. */
p = '20 에어샤워 팬 상자 (뒷벽 밖 · P12 Pro → 필터 → 노즐 구멍 25개)';
const FB = { y: 14.5, in: 12.2, w: 0.5, gapIn: 2, filter: 0.5, gapOut: 2, fan: 2.5 }, fbo = FB.in + 2 * FB.w;
const zIn = -z0 - FB.gapIn, zFil = zIn - FB.filter, zFan = zFil - FB.gapOut, zEnd = zFan - FB.fan;       // −12 · −12.5 · −14.5 · −17
for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) add(p, `노즐 구멍 ${i * 5 + j + 1}`, 'cyl', 25.9 + j * 1.8, 9.5 + i * 2.5, -z0, 1, 0.24, 1, '#212529', { rx: 90, ...(i === 4 && j === 4 ? { badge: '노즐 구멍 25개', dim: 'Ø1 × 25 (가로 간격 1.8 · 세로 2.5)' } : {}) });
const sides = [['위', 0, 1], ['아래', 0, -1], ['왼쪽', -1, 0], ['오른쪽', 1, 0]];
/* 네모 통: 바깥 크기 13.2×13.2 · 판 두께 0.5 · z0a ~ z0b */
const duct = (name, za, zb, color, op, extra) => sides.forEach(([w, sx, sy]) => add(p, `${name} ${w}`, 'box',
  xs + sx * (FB.in + FB.w) / 2, FB.y + sy * (FB.in + FB.w) / 2, (za + zb) / 2, sx ? FB.w : fbo, sx ? FB.in : FB.w, Math.abs(za - zb), color, Object.assign({ op }, w === '위' ? extra : {})));
duct('안쪽 통', -z0, zIn, '#f1f3f5', 0.55, { dim: `안쪽 통 ${f(fbo)}×${f(fbo)}×${f(FB.gapIn)}` });
duct('필터 틀', zIn, zFil, '#ffd8a8', 1, { badge: '마스크 필터 (갈아 끼움)', dim: `필터 틀 ${f(fbo)}×${f(fbo)}×${f(FB.filter)} · 앞뒤 이음매는 글루건` });
duct('바깥 통', zFil, zEnd, '#f1f3f5', 0.55, { dim: `바깥 통 ${f(fbo)}×${f(fbo)}×${f(FB.gapOut + FB.fan)}` });
sides.forEach(([w, sx, sy]) => add(p, `받침 띠 ${w} (팬 앞 틈 2)`, 'box',
  xs + sx * (FB.in / 2 - 0.25), FB.y + sy * (FB.in / 2 - 0.25), (zFil + zFan) / 2, sx ? 0.5 : FB.in, sx ? FB.in - 1 : 0.5, FB.gapOut, '#ffe8cc', { op: 0.6 }));
real(add(p, '마스크 필터 (덴탈 마스크를 펼친 한 장)', 'box', xs, FB.y, zIn - 0.12, FB.in, FB.in, 0.12, '#ffffff', { dim: '마스크 필터 12.2×12.2 · 얇은 천 한 장' }), 'mask_sheet', [FB.in, 0.12, FB.in], X, Z);
real(add(p, 'P12 Pro', 'box', xs, FB.y, (zFan + zEnd) / 2, 12, 12, FB.fan, '#1f5fb0', { badge: '에어샤워 팬', dim: 'P12 Pro 12×12×2.5' }), 'fan_120', [12, FB.fan, 12], X, neg(Z));
drawnBy(add(p, '날개', 'cyl', xs, FB.y, (zFan + zEnd) / 2, 11, FB.fan + 0.1, 11, '#5fa0e8', { rx: 90 }));
[-3.5, 3.5].forEach((dy, i) => add(p, `꼬치 ${i + 1} (Ø3mm · 팬이 뒤로 안 빠지게 · 손가락 막이)`, 'cyl', xs, FB.y + dy, zEnd - 0.15, 0.3, fbo, 0.3, '#212529', { rz: 90 }));
const legZ = 4.5, legH = FB.y - fbo / 2 - yDesk, legC = zEnd + legZ / 2;
[-1, 1].forEach((s, i) => add(p, `팬 상자 다리판 ${i ? '오른쪽' : '왼쪽'}`, 'box', xs + s * 5.6, yDesk + legH / 2, legC, 1, legH, legZ, '#dee2e6', i ? {} : { dim: `다리판 ${f(legZ)}×${f(legH)} · 우드락 2겹` }));
add(p, '팬 상자 다리 가로대', 'box', xs, 1, legC, 10.2, 3, 1, '#dee2e6');

/* ---------- 28 바깥 계단 ----------
   에어샤워실 바닥(y 8)이 책상(y −2)보다 10cm 높아요. 네모 판 10장을 긴 것부터 쌓아 목공 풀로 붙이고, 상자와는 찍찍이로만 붙여 옮길 때 떼요.
   한 단 1cm × 10단. 폭 7은 문 구멍 5의 양옆에 1씩. 배기 그릴(z −5.4까지 · 6부터) 앞은 비워요. */
p = '28 바깥 계단 (10단 · 우드락 5T 2겹 · 찍찍이로 떼는 방식)';
const ST = { n: 10, rise: 1, tread: 2, top: 4, w: 7, x0: WT + 0.5 };
for (let k = 1; k <= ST.n; k++) {
  const len = ST.top + (ST.n - k) * ST.tread;
  add(p, k === ST.n ? `${k}단 (층계참 · 에어샤워실 바닥 높이)` : `${k}단`, 'box', ST.x0 + len / 2, yDesk + (k - 0.5) * ST.rise, 0, len, ST.rise, ST.w, k % 2 ? '#e6d3b5' : '#dcc59e',
    k === 1 ? { dim: `계단 ${f(ST.top + (ST.n - 1) * ST.tread)}×${ST.w}×${ST.n * ST.rise} · 한 단 1 · 디딤 2` } : k === ST.n ? { dim: '층계참 깊이 4' } : {});
}

p = '21 바닥판 (구멍 없음) + 받침 다리';
add(p, '바닥판', 'box', WB / 2, 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#adb5bd', { dim: `바닥판 ${f(WB - 0.4)}×${f(D - 0.4)}` });
[[1, -z0 + 1], [1, z0 - 1], [WT - 1, -z0 + 1], [WT - 1, z0 - 1]].forEach((c, i) => add(p, '다리 ' + (i + 1), 'box', c[0], -1, c[1], 2, 2, 2, C.servo, i === 0 ? { dim: '다리 높이 2' } : {}));

/* ---------- 22 카메라 · 23 제어부 · 24 관통부 · 27 전원 (3D에는 220V 선과 어댑터에서 나오는 선만 그림 · 나머지 선과 길이는 tools/harness.py) ---------- */
p = '22 안쪽 카메라 OV5647 (모형 · 전원과 리본 안 이음)';
const cam = V(1.6, yB1 - 2.5, -z0 + 1.6);
real(add(p, '카메라 보드', 'box', cam.x - 0.05, cam.y, cam.z, 0.9, 2.4, 2.5, C.cam, { badge: '카메라 (모형)' }), 'ov5647', SZ.ov, neg(Z), Y);

/* 보드 크기: 메가 101.5×53.3 · Mega Sensor Shield V2.0은 메가 위에 포개짐 (100×58, 핀까지 20mm) · 파이 4 85×56 · MB-102 165×55 · AOD4184 34×17×12mm · 만능기판 9×7은 실측 전 */
p = '23 제어부 2층 (상자 밖 오른쪽 뒤 · 물과 떨어뜨림)';
const cX = WT + 6, cZ = -z0 - 11;                       // 왼쪽 · 뒤쪽 모서리 (44, −21)
const PCB = '#1b7f5c';
zone(p, '제어부 20×12×11', cX, yDesk, cZ, cX + 20, 9, cZ + 12, '#999999', 0.14, { dim: '제어부 20×12×11 · 2층' });
add(p, '아래층 판', 'box', cX + 10, -1.85, cZ + 6, 20, 0.3, 12, '#d5d9de');
add(p, '위층 판', 'box', cX + 10, 3.55, cZ + 6, 20, 0.3, 12, '#d5d9de', { op: 0.7 });
[[0.3, 0.3], [19.7, 0.3], [0.3, 11.7], [19.7, 11.7]].forEach((c, i) => add(p, '기둥 ' + (i + 1), 'box', cX + c[0], 0.85, cZ + c[1], 0.5, 5.1, 0.5, C.rail));
real(add(p, 'Arduino Mega 2560', 'box', cX + 5.6, 4.2 + SZ.mega[1] / 2, cZ + 9.0, ...SZ.mega, '#1971c2', { badge: '아두이노 메가', dim: 'Mega 2560 10.2×5.3' }), 'mega', SZ.mega);
real(add(p, 'Mega Sensor Shield V2.0', 'box', cX + 5.6, 4.2 + SZ.mega[1] + SZ.shield[1] / 2, cZ + 9.0, ...SZ.shield, '#0b7285', { dim: '쉴드 10×5.8' }), 'mega_shield', SZ.shield);
real(add(p, '라즈베리파이 4 (관제)', 'box', cX + 15.3, 4.2 + SZ.pi4[1] / 2, cZ + 9.0, ...SZ.pi4, '#2f9e44', { badge: '라즈베리파이 (관제)', dim: 'Pi 4 8.5×5.6' }), 'rpi4', SZ.pi4);
real(add(p, 'MB-102 브레드보드 (센서 레일)', 'box', cX + 9.25, 4.65, cZ + 3.2, 16.5, 0.9, 5.5, '#f8f9fa', { dim: 'MB-102 16.5×5.5' }), 'sensor_rail', [16.5, 0.9, 5.5]);
real(add(p, '만능기판 #2 팬 보드', 'box', cX + 5, -0.45, cZ + 3.8, 9, 1.5, 7, PCB, { dim: '팬 보드 9×7 (가정)' }), 'fan_board', [9, 1.5, 7]);
real(add(p, '만능기판 #1 서보 보드', 'box', cX + 15, -0.45, cZ + 3.8, 9, 1.5, 7, PCB, { dim: '서보 보드 9×7 (가정)' }), 'servo_board', [9, 1.5, 7]);
add(p, '미니 브레드보드 받침 (위층 판 왼쪽 덧판)', 'box', cX - 2.4, 3.55, cZ + 9, 4.8, 0.3, 5, '#d5d9de', { op: 0.7 });
real(add(p, '미니 브레드보드 (NTC용 10kΩ 2개)', 'box', cX - 2.4, 4.15, cZ + 9, 3.5, 0.9, 4.6, '#f8f9fa', { dim: '미니 브레드보드 4.6×3.5 (가정)' }), 'mini_breadboard', [3.5, 0.9, 4.6]);
[1, 2, 3, 4].forEach(i => real(add(p, 'AOD4184 MOSFET #' + i, 'box', cX + 2.1 + (i - 1) * 3.7, -1.2 + SZ.fet[1] / 2, cZ + 9.6, ...SZ.fet, '#c92a2a', i === 1 ? { dim: 'AOD4184 3.4×1.7 ×4' } : {}), 'aod4184', SZ.fet));
real(add(p, '일체형 레버 · 퓨즈 홀더 자리', 'box', cX + 16.8, -0.5, cZ + 9.6, 5.4, 1.6, 3.2, '#f08c00', { dim: '레버 · 퓨즈 홀더 자리 (가정)' }), 'fuse_block', [5.4, 1.6, 3.2]);
real(add(p, 'RGB LED #1 (상태 표시)', 'box', 62.6, 8, -9.2 + SZ.rgb[1] / 2, 2.4, 2.0, 1.26, '#fab005', { badge: 'LED 상태', dim: 'RGB LED 2.4×2 · D41 · D42 · D43' }), 'rgb_led', SZ.rgb, X, Z);

/* 6구 멀티탭 1개에 어댑터 6개를 모두 꽂아요. 1 ~ 3번 = 12V, 4 ~ 6번 = 5V 충전기와 파이 (왼쪽부터).
   1 ~ 3번은 플러그를 꽂고 220V 선으로 앞쪽 어댑터에 이어요. 어댑터 3개도 구 번호 순서로 놓아 선이 서로 안 겹쳐요.
   어댑터 사이는 C13 플러그(약 3cm)와 선이 꺾일 자리만큼 띄워요.
   물(가습실 · 응결수 병)과 반대쪽인 제어부 뒤에 두고, 물이 흘러도 안 닿게 책상에서 3 띄워요. 크기는 실측 전. */
p = '27 6구 멀티탭 1개 · 어댑터 (제어부 뒤 · 책상에서 3 띄움 · 물과 반대쪽)';
const lift = 3, yL = yDesk + lift, sL = 34, sZ = cZ - 14, sX = WT + 18;       // 멀티탭 가운데 x 56, z −35
const onLift = (name, kind, size, x, z, sx, sy, sz, color, extra) => {
  real(add(p, name, 'box', x, yL + sy / 2, z, sx, sy, sz, color, extra), kind, size || [sx, sy, sz]);
  [-1, 1].forEach((s, i) => add(p, `띄움 받침 · ${name.split(' (')[0]} ${i + 1}`, 'box', x + s * (sx / 2 - 2), yDesk + lift / 2, z, 2, lift, sz - 0.5, C.wood));
};
/* 모양의 폭 4.6은 사진 비율이에요 (칸 하나가 거의 정사각형). 자리는 6.5로 넉넉히 둬요. */
onLift('멀티탭 (6구 · 어댑터 6개 모두)', 'power_strip', [sL, 4.2, 4.6], sX, sZ, sL, 4.2, 6.5, '#f8f9fa', { badge: '멀티탭 (6구)', dim: '6구 멀티탭 34×6.5×4.2 (가정) · 책상에서 3 띄움' });
const tapP = (sL - 3) / 7, hole = i => sX - sL / 2 + 1.5 + tapP * (i - 0.5), yTap = yL + 4.2;   // 구 6개 + 스위치 1칸을 같은 간격으로 · 구는 왼쪽부터 1 ~ 6
for (let i = 1; i <= 6; i++) drawnBy(add(p, `멀티탭 ${i}번 구`, 'cyl', hole(i), yTap, sZ, 3.8, 0.1, 3.8, '#adb5bd'));
real(add(p, '서보용 5V 3A 어댑터 COK-2310 (멀티탭 4번)', 'box', hole(4), yTap + 2, sZ, 4, 4, 4, '#343a40', { dim: '5V 어댑터 4×4×4 (가정)' }), 'cok2310', [4, 4, 4]);
real(add(p, 'SRM05020 (5V 2A · 센서 레일 · 멀티탭 5번)', 'box', hole(5), yTap + 2, sZ, 4, 4, 4, '#343a40'), 'srm05020', [4, 4, 4]);
real(add(p, 'W&T 5V 3A (라즈베리파이 · 멀티탭 6번)', 'box', hole(6), yTap + 2, sZ, 4, 4, 4, '#343a40'), 'wt_5v3a', [3.9, 2.7, 2.8], V(1, 0, 1).normalize(), Y, [0, -0.65, 0]);
const bkZ = cZ - 6, bk = [WT - 9.2, WT + 15.5, WT + 34.5], yBk = yL + 2;        // 어댑터 3개의 가운데
onLift('12V 10A 어댑터 #1 (제습 · 멀티탭 1번)', 'brick_10a', null, bk[0], bkZ, 17, 4, 7, '#212529', { badge: '어댑터 자리', dim: '12V 10A 어댑터 17×7×4 (가정)' });
onLift('12V 10A 어댑터 #2 (재가열 · 멀티탭 2번)', 'brick_10a', null, bk[1], bkZ, 17, 4, 7, '#212529');
onLift('12V 5A 어댑터 (팬 보드 · 멀티탭 3번)', 'brick_5a', null, bk[2], bkZ, 12, 3.5, 5, '#212529', { dim: '12V 5A 어댑터 12×5×3.5 (가정)' });
/* 플러그: 접지형 Ø3.9, 구 안으로 1.4 들어감. 선은 앞(어댑터 쪽)으로 나와요 */
const plugY = yTap + 0.3, yOut = plugY + 0.4, zOut = sZ + 3.4;
['12V 10A #1', '12V 10A #2', '12V 5A'].forEach((n, i) => real(add(p, `220V 플러그 (${n} · 멀티탭 ${i + 1}번)`, 'cyl', hole(i + 1), plugY, sZ, 3.9, 3.4, 3.9, '#212529', i ? {} : { dim: '접지형 플러그 Ø3.9 (가정)' }), 'mains_plug', [3.9, 3.4, 3.9]));
const BLACK = '#212529', x10 = b => b - 11.8;                                    // 12V 10A의 C13 플러그 끝
cord(p, '220V 선 (멀티탭 1번 → 12V 10A #1)', [[hole(1), yOut, zOut], [hole(1), yOut, zOut + 0.5], [x10(bk[0]) - 1.6, yOut, zOut + 0.5], [x10(bk[0]) - 1.6, yBk, bkZ], [x10(bk[0]), yBk, bkZ]], 0.75, BLACK, { c: '#17191c' });
cord(p, '220V 선 (멀티탭 2번 → 12V 10A #2)', [[hole(2), yOut, zOut], [hole(2), yOut, zOut + 0.5], [hole(2) - 0.6, yBk - 0.6, zOut + 0.4], [x10(bk[1]) - 1.1, yBk - 0.6, zOut + 0.4], [x10(bk[1]) - 1.1, yBk, bkZ], [x10(bk[1]), yBk, bkZ]], 0.75, BLACK, { c: '#17191c' });
const b5L = bk[2] - 6 - 1.2, b5Y = yL + 1.75;
cord(p, '220V 선 (멀티탭 3번 → 12V 5A)', [[hole(3), yOut, zOut], [hole(3), yOut, zOut + 0.5], [b5L - 0.7, yOut, zOut + 0.5], [b5L - 0.7, b5Y, bkZ], [b5L + 0.4, b5Y, bkZ]], 0.6, BLACK, { c: '#17191c' });
/* 멀티탭 선은 스위치가 있는 오른쪽 끝(상자 반대쪽)에서 나와 책상 뒤로 넘어가요. 벽 콘센트 자리는 정해지지 않아 책상 뒤까지만 그려요 */
cord(p, '멀티탭 전원선 (벽 콘센트로 · 5m)', [[sX + sL / 2 + 1.6, yL + 2.1, sZ], [sX + sL / 2 + 4, yL + 2.1, sZ], [sX + sL / 2 + 4, yL + 1, sZ - 7], [sX + sL / 2 + 4, yL - 13, sZ - 7]], 0.9, BLACK, { c: '#17191c', f: 3 });
/* 12V 선 3개: 어댑터 오른쪽 끝에서 나와 제어부 뒤로 들어가고, 보드 위를 지나 레버 · 퓨즈 홀더 자리로 내려가요 */
const zIn1 = cZ - 1.5, yLow = 2.1, zLv = cZ + 8.6;
const dc = (name, x0, y0, xT, x1, yH, zH) => cord(p, `12V 선 (${name} → 레버 · 퓨즈 홀더 자리)`, [[x0, y0, bkZ], [xT, y0, bkZ], [xT, yH, zH], [x1, yH, zH], [x1, yLow, zH + 1.4], [x1, yLow, zLv], [x1, 0.35, zLv]], 0.45, BLACK, { c: '#17191c' });
dc('12V 10A #1', bk[0] + 9.4, yBk, bk[0] + 10.1, cX + 15.2, 2.6, zIn1);
dc('12V 10A #2', bk[1] + 9.4, yBk, bk[1] + 10, cX + 16.8, 3, zIn1);
dc('12V 5A', bk[2] + 7, b5Y, bk[2] + 7.6, cX + 18.4, 1.2, zIn1 - 0.6);
/* 5V 선 3개: 충전기에서 나와 어댑터 위를 넘어 보드로 */
const yUp = 8.6, USB = 0.4;
cord(p, 'USB-A 선 (COK-2310 → 서보 보드)', [[hole(4) - 0.6, yTap + 5.2, sZ - 0.6], [hole(4) - 0.6, yTap + 6.6, sZ - 0.6], [hole(4) - 0.6, yUp, sZ + 6], [cX + 13, yUp - 1, cZ - 2.4], [cX + 13, 2, cZ - 1], [cX + 13, 2, cZ + 2], [cX + 13, 0.35, cZ + 2]], USB, '#f1f3f5', { c: '#eceff1' });
cord(p, '5V 선 (SRM05020 → 센서 레일 MB-102)', [[hole(5) + 1.8, yTap + 2.8, sZ + 1.8], [hole(5) + 2.4, yTap + 2.8, sZ + 2.4], [hole(5) + 2.4, yUp, sZ + 7], [cX + 18.4, yUp, cZ - 1], [cX + 18.4, 5.3, cZ + 2.2], [cX + 17.3, 5.2, cZ + 2.2]], USB, BLACK, { c: '#17191c' });
const PIY = 4.78;                                                             // 라즈베리파이 USB-C 구멍 높이
cord(p, 'USB-C 선 (W&T → 라즈베리파이)', [[hole(6) + 2.1, yTap + 1.35, sZ + 2.1], [hole(6) + 2.7, yTap + 1.35, sZ + 2.7], [hole(6) + 2.6, yUp, sZ + 7], [cX + 22, yUp, cZ], [cX + 22, 5.2, cZ + 13], [cX + 12.45, PIY, cZ + 14.2], [cX + 12.45, PIY, cZ + 11.95]], USB, BLACK, { c: '#17191c', f: 2 });
const yP = yB0 + 14;
real(add('24 케이블 관통부 (B 뒷벽 · 그로밋 + 글루건)', '관통부', 'box', WB / 2, yP, -z0 - 0.3, 8, 3, 0.6, '#343a40', { dim: '케이블 관통부 8×3' }), 'grommet', [8, 3, 0.6]);

/* ---------- 센서 12개: S1, S5 ~ S15 (S2 · S3 · S4 DHT11은 뺐고 번호는 그대로 둠 · 이름 = 종류-자리(역할) · 같은 종류는 같은 색 · 까닭은 구조/센서_자리와_보정.md) ----------
   청정 구역 센서는 B 바닥에서 약 10cm 같은 높이: HEPA 바로 아래보다 고르고, 바닥의 플랩 구멍 바람도 피해요. */
const S = (part, name, x, y, z, sx, sy, sz, color, badge, extra) => add(part, name, 'box', x, y, z, sx, sy, sz, color, Object.assign({ badge: part.split(' ')[0] + ' ' + badge }, extra || {}));
/* S1 팔: 뒷벽에서 2.8cm. x 14.3 ~ 18.3은 플랩 3(x 13.5까지)과 SDP810 호스(x 19) 사이,
   안쪽 문이 도는 자리(z −2)보다 뒤, 안쪽 카메라 자리에서 문을 보는 줄(이 x에서 z −5.8보다 앞)보다 뒤예요. */
const yS1 = yB0 + 10, armX = 16.3, zArm = -z0 + 1.7, zPl = zArm + 0.5;     // 팔 끝 = 받침판 뒷면 · zPl = 받침판 앞면
p = 'S1 온습도·기압-청정 (메인 · 기준) — AHT20+BMP280 온도 · 습도 · 기압 (파이 3.3V I2C)';
real(S(p, 'AHT20+BMP280 기판', armX, yS1, zPl + SZ.aht[1] / 2, 2, 1.6, 0.45, C.thMain, '온습도·기압-청정 (메인)', { main: true, dim: 'AHT20+BMP280 2.0×1.6' }), 'aht20_bmp280', SZ.aht, X, Z);
add(p, '뒷벽 팔', 'box', armX, yS1 - 1, (-z0 + zArm) / 2, 0.5, 4, zArm + z0, C.wood);
add(p, '센서 받침판 (우드락 5T)', 'box', armX, yS1 - 1, zArm + 0.25, 3, 4, 0.5, C.wood, { dim: '받침판 3×4 · 뒷벽에서 1.7~2.2' });
/* 외기 센서 2개(가스 · 먼지)는 들어오는 바깥 공기 옆, 윗면 한곳에 */
real(S('S5 가스-외기 (기준) — MQ-135 (메가 A2 · 외기 흡입구 옆)', 'MQ-135', xR(22), yA1 + SZ.mq[1] / 2, -8, 3.2, 2.36, 2, C.mq, '가스-외기 (기준)', { dim: 'MQ-135 3.2×2' }), 'mq135', SZ.mq, neg(Z), Y);
/* 리턴 플랩 3 왼쪽 0.7 옆: 빠져나가는 공기를 재고 히터 열도 바로 나가요 */
real(S('S6 가스-청정 (비교) — MQ-135 (메가 A4 · 리턴 플랩 3 옆)', 'MQ-135', 5.2, yB0 + SZ.mq[1] / 2, -3.5, 3.2, 2.36, 2, C.mq, '가스-청정 (비교)'), 'mq135', SZ.mq, neg(Z), Y);
p = 'S7 먼지-청정 (메인) — PM-G7 (메가 D17 · 작업 높이)';
real(S(p, 'PM-G7', 12, yB0 + 11, 1, 4.7, 1.2, 3.6, C.pm, '먼지-청정 (메인)', { dim: 'PM-G7 4.7×3.6×1.2' }), 'pm_g7', SZ.pmg7, neg(X), Y);
add(p, '받침대', 'cyl', 12, yB0 + 5.2, 1, 0.5, 10.4, 0.5, '#888');
/* 가림판: HEPA에서 내려오는 바람이 PM-G7 흡입구에 바로 닿지 않게 1.5cm 위에. 5×4보다 크면 HEPA 바람을 더 가려요. */
add(p, '가림판 (우드락 5T)', 'box', 12, yB0 + 13.35, 1, 5, 0.5, 4, C.wood, { op: 0.8, dim: '가림판 5×4 · PM-G7 위 1.5' });
[-1, 1].forEach((k, i) => add(p, `가림판 기둥 ${i + 1} (꼬치 Ø3mm · 판 옆면에 붙임)`, 'cyl', 12 + k * 2.6, yB0 + 12, 1, 0.3, 3.2, 0.3, '#888'));
real(S('S8 먼지-외기 (비교) — PPD42NS (메가 D25 · 세워서 · 윗면)', 'PPD42NS', 8, yA1 + 2.95, -8, 4.4, 5.9, 1.6, C.pm, '먼지-외기 (비교)', { dim: 'PPD42NS 5.9×4.4×1.6' }), 'ppd42ns', SZ.ppd);
p = 'S9 차압-청정↔외기 — SDP810 (메가 D20 · D21 · B 뒷벽 밖)';
const yS9 = yB0 + hB / 2;
/* 두 노즐이 모두 위를 봐요. 노즐 하나는 호스로 뒷벽 구멍(높이 10cm)에, 다른 하나는 실내로 열어 둬요. 핀은 아래쪽이에요. */
const xS9 = WB - 5, zN = -z0 - 1.58, yN = yS9 - 0.95;                         // 청정 쪽 노즐 x · 노즐 z · 노즐 끝 높이
real(S(p, 'SDP810', xS9 - 0.5, yS9 - 2.15, -z0 - 1.4, 2.8, 2.4, 1.8, C.dp, '차압-청정↔외기', { dim: 'SDP810 2.8×2.4×1.8' }), 'sdp810', SZ.sdp, neg(X), Y);
seg(p, '포트 → 청정 구역 (뒷벽 중간 높이)', [xS9, yS9, zN], [xS9, yS9, -z0 + 1], 0.5, C.dp);
seg(p, '호스 세로 (청정 쪽 노즐)', [xS9, yN - 0.5, zN], [xS9, yS9, zN], 0.5, C.dp);
seg(p, '호스 세로 (실내 쪽 노즐)', [xS9 - 1, yN - 0.5, zN], [xS9 - 1, yS9, zN], 0.5, C.dp);
seg(p, '포트 → 실내', [xS9 - 1, yS9, zN], [xS9 - 1, yS9, -z0 - 5], 0.5, C.dp);
const yS10 = yB0 + 4;                                                            // 사람 모형 키 7의 가운데쯤
add('S10 사람-에어샤워실 — HC-SR04 초음파 (메가 D34 · D35 · 서는 자리 앞)', '초음파 선반 (칸막이와 L1 살에 붙임 · 우드락 5T)', 'box', WB + 2.5, yS10 - 1.25, z0 - 0.95, 4.8, 0.5, 1.7, C.wood, { dim: '초음파 선반 4.8×1.7' });
/* 바깥문이 지나가는 자리(x 33 ~ 38)를 피해 안쪽 문 쪽에: 열린 문을 사람으로 보지 않게 */
real(S('S10 사람-에어샤워실 — HC-SR04 초음파 (메가 D34 · D35 · 서는 자리 앞)', 'HC-SR04', WB + 2.6, yS10, z0 - 0.8, 4.5, 2, 1.5, C.us, '사람-에어샤워실'), 'hcsr04', SZ.hc, neg(X), Y);
real(S('S11 방열판-제습 (얼음 막기) — NTC (메가 A0 · 작은 방열판 탭)', 'NTC', WT - 0.05, yk4 - 1.6, 2.95, 0.6, 0.6, 0.6, C.ntc, '방열판-제습'), 'ntc', [0.6, 0.6, 0.6], X, Y);
real(S('S12 방열판-재가열 (과열 막기) — NTC (메가 A1 · 큰 방열판 옆)', 'NTC', WT - 0.35, yk7 - 3.0, 5.05, 0.6, 0.6, 0.6, C.ntc, '방열판-재가열'), 'ntc', [0.6, 0.6, 0.6], X, Y);

/* 물 센서 기판은 늘 말라 있는 바깥 물받이에 세워요. 은색 줄이 있는 아래쪽만 물에 닿고, 핀과 부품은 4.3cm 위에 있어요. 가습실 팬(z ±4)을 피해 뒤쪽 구석이에요. */
real(add('S13 누수-가습실 (물 막기) — Water Sensor 기판 (메가 A3 · 바깥 물받이 왼쪽 뒤)', 'Water Sensor (줄무늬가 아래)', 'box', 0.92, wtY1 + 0.05 + SZ.water[1] / 2, -7, SZ.water[2], SZ.water[1], SZ.water[0], '#c92a2a', { badge: 'S13 누수-가습실', dim: 'Water Sensor 2×6 (추정) · A3' }), 'water_sensor', SZ.water, neg(Z), Y);
p = 'S14 문 닫힘-바깥문 — 리드 스위치 KY-021 + 자석 (메가 D22 · 문 구멍 옆 벽)';
doorSwitch(p, WT, dZ, dY, 'D22', 'S14 문 닫힘-바깥문');
p = 'S15 문 닫힘-안쪽 문 — 리드 스위치 KY-021 + 자석 (메가 D24 · 문 구멍 옆 벽)';
doorSwitch(p, WB, dZ, dY, 'D24', 'S15 문 닫힘-안쪽 문');

/* ---------- 30 전시 배치: 실제 크기 사람 감지 공간 (청정 구역 B의 10배) ----------
   B 안쪽 24 × 20 × 20을 10배 하면 2.4 × 2.0 × 2.0m, 카메라 높이도 천장 높이와 같은 2.0m예요 (결정 144, 145). 에어샤워실은 벽에 가려 카메라에 안 보여서 오른쪽 벽과 문까지만 그려요.
   카메라 거리와 각도는 pi/vision/rig-plan.py plan(6, 2.4, 2.0, cam_h=2.0) 값. 스탠드 · 벽 · 문 · 프레임 · 사람 키 · 책상 높이는 정하기 전이라 추정이에요. */
const EXH = '30 전시 배치 · 실제 크기 사람 감지 공간 (청정 구역의 10배 · 처음에는 숨김)';
{
  p = EXH;
  const k = 10, F = yDesk - 72, SW = WB * k, SD = D * k, SH = 200, x0 = WT + 101, x1 = x0 + SW, xc = (x0 + x1) / 2, zB = -39, zF = zB + SD, zc = (zB + zF) / 2;   // 모형 B의 (x, z + 10) ↔ 실제 (x0 + 10x, zB + 10(z + 10))
  const RIG = { tall: 185, margin: 3 };                      // rig-plan.py의 조건. tools/exhibition.py가 거리와 각도까지 맞는지 확인해요
  const camH = 200, dist = 225, tilt = 21.8, hf = 55.3, vf = 42.9, T = rad(tilt), yc = F + camH, zL = zF + dist;
  const P = (n, type, x, y, z, sx, sy, sz, c, e) => add(p, n, type, x, y, z, sx, sy, sz, c, e);
  zone(p, '사람 감지 공간 (청정 구역 10배)', x0, F, zB, x1, F + SH, zF, '#8cc3ee', 0.05, { dim: '사람 감지 공간 2.4×2.0×2.0m · 모형 청정 구역 24×20×20cm의 10배', badge: '사람 감지 공간 2.4 × 2.0 × 2.0m' });
  P('책상 (모형 자리 · 높이 72 가정)', 'box', WT / 2, yDesk - 1.5, -8, 120, 3, 62, '#d9c27a');
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([a, b], i) => P('책상 다리 ' + (i + 1), 'box', WT / 2 + a * 56, F + 34.5, -8 + b * 27, 4, 69, 4, '#d9c27a'));

  const DW = 90, DH = 190, dz0 = zB + (dZ + z0 + WALK.w / 2) * k - DW / 2, dz1 = dz0 + DW;      // 실제 크기 문 구멍의 폭 · 높이 · 앞뒤 끝 (결정 146). 가운데는 모형 안쪽 문의 10배 자리
  /* 바닥 매트와 ArUco 마커 4장: 마커 그림은 DICT_4X4_50의 40 ~ 43번, 자리는 pi/vision/markers.py와 같음 (검은 칸 15, 매트 끝에서 2) */
  const MK = { size: 15, inset: 2 }, at = MK.size / 2 + MK.inset;
  const BITS = { 40: ['0001', '0111', '0001', '1000'], 41: ['0010', '1010', '0010', '1000'], 42: ['0011', '0010', '1000', '1100'], 43: ['0011', '1000', '1011', '0010'] };
  const SPOT = [[40, '뒤 왼쪽', x0 + at, zB + at], [41, '뒤 오른쪽', x1 - at, zB + at], [42, '앞 오른쪽', x1 - at, zF - at], [43, '앞 왼쪽', x0 + at, zF - at]];
  Object.assign(real(P('바닥 매트 (B 청정 구역 10배 인쇄)', 'box', xc, F + 0.15, zc, SW, 0.3, SD, '#dcebf7', { dim: '바닥 매트 2.4×2.0m · 격자 한 칸 10cm' }), 'floor_mat', [SW, 0.3, SD]).shape, { m: {
    k, w: WB, d: D, mark: MK.size, door: [R((dz0 - zB) / k), R((dz1 - zB) / k)], flaps: FL.at.map(a => [a[0], a[1] + z0, FL.w, FL.d]), spots: [[armX, zPl + z0, 'S1'], [5.2, -3.5 + z0, 'S6'], [12, 1 + z0, 'S7']],
    marks: SPOT.map(q => [R((q[2] - x0) / k), R((q[3] - zB) / k)]), pts: [5, 10, 15].flatMap(z => [5, 9.5, 14.5, 19].map(x => [x, z])) } });
  SPOT.forEach(([id, n, x, z], i) => { real(P(`ArUco 마커 ID ${id} (${n})`, 'box', x, F + 0.35, z, MK.size, 0.06, MK.size, '#212529', i === 3 ? { dim: 'ArUco 15×15 · 매트 끝에서 2' } : {}), 'aruco', [MK.size, 0.06, MK.size]).shape.m = { b: BITS[id] }; });

  /* 프레임: 안쪽 2.4 × 2.0 × 2.0을 비우고 바깥에 세움. 천장은 열어 둠 (위 살은 카메라 화면 위쪽 끝보다 높음) */
  const e = 1.5, al = (n, x, z, ry) => real(P('프로파일 ' + n, 'box', x, F + SH / 2 + 0.5, z, 3, SH - 1, 3, '#ced4da', ry), 'profile', [3, SH - 1, 3]);
  const wt = 0.5, ox0 = x0 - e - wt, ox1 = x1 + e + wt, oz = zB - e - wt;      // 벽판 두께만큼 바깥
  [['왼쪽 뒤', ox0, oz], ['오른쪽 뒤', ox1, oz], ['왼쪽 앞', ox0, zF - e], ['오른쪽 앞', ox1, zF - e], ['뒤 가운데', xc, oz]].forEach(([n, x, z], i) => {
    al('기둥 ' + n, x, z, i ? {} : { dim: '프로파일 3×3 · 높이 2.0m (추정)' }); P('프로파일 바닥판 ' + n, 'box', x + Math.sign(x - xc) * 3.1, F + 0.5, i === 2 || i === 3 ? z - 3 : z - 3.1, 9, 1, 9, '#adb5bd');
  });
  const beam = (n, x, z, L, along) => real(P('프로파일 위 살 ' + n, 'box', x, F + SH + 1.5, z, along === 'x' ? L : 3, 3, along === 'x' ? 3 : L, '#ced4da'), 'profile', [3, L, 3], Y, along === 'x' ? X : Z);
  beam('뒤', xc, oz, ox1 - ox0 + 3, 'x'); beam('왼쪽', ox0, (oz + zF) / 2 + e / 2, zF - oz - e, 'z'); beam('오른쪽', ox1, (oz + zF) / 2 + e / 2, zF - oz - e, 'z');

  /* 벽: 뒤 · 왼쪽 · 오른쪽(에어샤워실 쪽, 문 있음). 카메라가 보는 앞쪽은 벽 없이 비워 둠. 문은 모형(5 × 8)의 10배가 아니라 사람이 지나는 0.9 × 1.9m */
  const WALL = '#f1f5f8', wall = (n, x, y, z, sx, sy, sz, ex) => P('칸막이 ' + n, 'box', x, y, z, sx, sy, sz, WALL, Object.assign({ op: 0.35 }, ex));
  const tall = [F + SH / 2, SH];
  wall('뒷벽', xc, tall[0], zB - wt / 2, SW + 2 * wt, tall[1], wt, { dim: '뒷벽 2.4×2.0m' }); wall('왼쪽 벽', x0 - wt / 2, tall[0], zc, wt, tall[1], SD);
  wall('오른쪽 벽 · 문 뒤', x1 + wt / 2, tall[0], (zB + dz0) / 2, wt, tall[1], dz0 - zB, { badge: '에어샤워실 쪽 벽과 문 (안은 카메라에 안 보임)' }); wall('오른쪽 벽 · 문 앞', x1 + wt / 2, tall[0], (dz1 + zF) / 2, wt, tall[1], zF - dz1); wall('오른쪽 벽 · 문 위', x1 + wt / 2, F + (DH + SH) / 2, (dz0 + dz1) / 2, wt, SH - DH, dz1 - dz0);
  const DR = '안쪽 문 (에어샤워실 쪽)', xD = x1 + wt / 2;
  real(P(DR, 'box', xD, F + 1 + (DH - 3.6) / 2, (dz0 + dz1) / 2, 3, DH - 3.6, dz1 - dz0 - 5.4, C.door, { dim: `문 구멍 ${dz1 - dz0}×${DH} ` }), 'clean_door', [dz1 - dz0 - 5.4, DH - 3.6, 3], Z, Y);
  [['뒤', dz0 + 1.2], ['앞', dz1 - 1.2]].forEach(([n, z]) => P('큰 문 테두리 ' + n, 'box', xD, F + 0.3 + (DH - 0.3) / 2, z, 5, DH - 0.3, 2.4, C.door)); P('큰 문 테두리 위', 'box', xD, F + DH - 1.2, (dz0 + dz1) / 2, 5, 2.4, dz1 - dz0 - 4.8, C.door);

  real(P('사람 (방진복 · 키 175 · 추정)', 'box', xc, F + 0.3 + 87.5, zc, 62, 175, 34, '#e9eff5', { badge: '노광 구역 복장 예시 (후드 · 마스크 · 보안경 · 방진복 · 장갑 · 부츠)', dim: '키 175 (추정)' }), 'gowned_person', [62, 175, 34]);

  /* 노란 조명: 노광 구역은 감광액이 반응하지 않게 자외선과 파란빛을 뺀 조명을 써요 (결정 148, 제안 · 산 물건이 아님). 위 살 위에 얹어서 카메라 화면 위쪽 끝보다 높음 */
  [['왼쪽', ox0], ['오른쪽', ox1]].forEach(([n, x], i) => real(P(`노란 조명 ${n} (예시 · 아직 없음)`, 'box', x, F + SH + 4.5, zc, 4, 3, 150, '#ffc400', i ? {} : { badge: '노란 조명 (예시 · 아직 없음)', dim: '노란 조명 길이 1.5m (추정)' }), 'yellow_bar', [4, 3, 150]));

  /* 카메라: 렌즈 가운데가 높이 2.0m, 매트 앞 끝에서 2.25m. 아래로 숙인 축(앞 f · 위 u)에서 볼헤드와 스탠드 자리를 차례로 구함 */
  const fw = V(0, -Math.sin(T), -Math.cos(T)), up = V(0, Math.cos(T), -Math.sin(T)), lens = V(xc, yc, zL), on = (o, a, b) => o.clone().addScaledVector(up, a).addScaledVector(fw, b);
  const cam = on(lens, -0.44, -1.4), base = on(cam, -2.6, -1.41), ball = on(base, -2.87, 0);
  real(P('HQ 카메라 IMX477 + CS 6mm 렌즈 (아래로 21.8°)', 'box', ...cam.toArray(), 3.8, 5.2, 4.57, C.cam, { rx: -tilt, badge: '외부 HQ 카메라 IMX477 · 높이 2.0m', dim: '카메라 높이 2.0m · 매트 앞 끝까지 2.25m · 아래로 21.8°' }), 'hq_camera_6mm', [3.8, 5.2, 4.57], neg(X), Y);
  real(P('스탠드 볼헤드 (추정)', 'box', ball.x, ball.y - 0.5, ball.z, 3.8, 6.6, 3.8, '#212529'), 'ball_head', [3.8, 6.6, 3.8], X, Y, [0, 0.5, 0]).shape.m = { t: tilt };
  const top = ball.y - 3.8, sh = top - F, zS = ball.z;
  real(P('스탠드 기둥과 다리 (추정)', 'box', xc, F + sh / 2, zS, 3.8, sh, 3.8, '#495057', { dim: '스탠드 다리 벌린 폭 약 0.9m (추정)' }), 'light_stand', [94, sh, 94]);

  /* 카메라 옆 컴퓨터 (아직 없음 · 예정): 라즈베리파이 5 위에 NPU 보드. 카메라 단자가 위를 보게 세워서 리본이 30cm 안에 닿음 */
  const yP5 = yc - 20.5, px = xc + 2.9, h5 = 3.15, zPl5 = zS + 0.82, zFace = zPl5 + 2.55, zP5 = zFace + h5 / 2, zPcb = zFace + 0.25 + 0.16;   // 보드 가운데 높이 · x · 판 앞면 · 보드 윗면
  real(P('컴퓨터 받침판 (기둥에 무는 집게)', 'box', px - 1, yP5, zPl5, 12, 9, 5.1, '#343a40'), 'pole_plate', [12, 9, 5.1], X, Y);
  real(P('라즈베리파이 5 + NPU 보드 (HAT+ 규격 · 예정)', 'box', px, yP5, zP5, 8.5, 5.66, h5, '#2f9e44', { badge: '라즈베리파이 5 + NPU 보드 (예정)', dim: '파이 5 8.5×5.6 · NPU 보드 6.5×5.65' }), 'pi5_npu', [8.5, h5, 5.66], neg(X), Z);

  /* 카메라 리본 30cm (22핀 ↔ 15핀): 보드에서 뒤로 나와 옆으로 꺾고, 한 번 접어 카메라 뒤로 올라감 */
  const flat = (n, c, size, right, pts, w, ex) => { const o = P(n, 'box', c[0], c[1], c[2], ...size, '#eef0f2', ex); real(o, 'flat_cable', [1, 1, w], right, right === X ? Z : Y); o.shape.b = size; o.shape.p = pts.map(R); return o; };
  const xs = px - 0.65, yr = yP5 + 1.9, zr = zPcb + 1.6 + 0.16 + 1.5, tail = on(cam, -1.5, -2.14), r1 = on(cam, -2.05, -2.2), r2 = on(cam, -2.25, -3.9);          // 볼헤드 뒤로 돌아 내려감
  flat('카메라 리본 (보드 쪽 · 22핀)', [xs - 1.5, yr, zr - 1], [3, 1.2, 2], X, [[xs, zPcb + 0.5], [xs, zr], [xc - 0.8, zr]].flatMap(q => [q[0] - (xs - 1.5), q[1] - (zr - 1)]), 1.15);
  const cy = (yr + tail.y) / 2, cz2 = (zr + tail.z) / 2, rib = [[zr, yr - 0.57], [zr, yr + 6], [ball.z + 2.6, ball.y - 3], [r2.z, r2.y], [r1.z, r1.y], [tail.z, tail.y]];
  flat('카메라 리본 (카메라 쪽 · 15핀)', [xc, cy, cz2], [1.6, tail.y - yr, 2], Z, rib.flatMap(q => [q[0] - cz2, q[1] - cy]), 1.6, { dim: '카메라 리본 30cm (파이 5용 22핀 ↔ 15핀)' });
  const ribL = (zr - zPcb - 0.5) + (xs - xc) + rib.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - rib[i][0], q[1] - rib[i][1]), 0);
  if (ribL > 29) throw new Error('카메라 리본 30cm로 모자라요: ' + ribL.toFixed(1));

  /* 전원: 27W 어댑터를 기둥의 연장선 콘센트에 꽂음. 벽 콘센트 자리는 정하기 전 */
  const yE = F + 70, zE = zS + 3.6, ux = px + 3.13, uy = yP5 + 2.94, uz = zPcb + 0.16;
  real(P('연장선 콘센트 (기둥에 묶음 · 추정)', 'box', xc, yE, zE, 6, 10, 3.6, '#eceff1'), 'extension_socket', [6, 10, 3.6]); [-3.5, 3.5].forEach((d, i) => P('연장선 묶는 끈 ' + (i + 1), 'cyl', xc, yE + d, zS, 3.9, 0.8, 3.9, '#343a40'));
  real(P('27W USB-C 어댑터 (파이 5용)', 'box', xc, yE + 1.2, zE + 1.8 + 1.45, 5.2, 5.2, 2.9, '#f1f3f5', { dim: '27W 어댑터 5.2×5.2' }), 'usb_c_27w', [5.2, 5.2, 2.9]);
  P('USB-C 플러그', 'box', ux, uy + 1, uz, 1.1, 1.9, 0.62, '#f1f3f5');
  const zA = zE + 1.8 + 1.45;
  cord(p, 'USB-C 전원선', [[ux, uy + 1.9, uz], [ux, uy + 4, uz], [ux + 3, uy + 4, uz], [ux + 3, yP5 - 8, uz], [xc + 2, yP5 - 20, zA], [xc, yE + 20, zA], [xc, yE + 3.8, zA]], 0.38, '#f1f3f5', { c: '#f1f3f5', f: 2 });
  cord(p, '연장선 (벽 콘센트까지 · 자리 정하기 전)', [[xc, yE - 6, zE], [xc, yE - 9, zE], [xc + 11, yE - 16, zE + 5], [xc + 20, F + 0.5, zE + 12], [xc + 16, F + 0.5, zE + 45], [xc + 16, F + 0.5, zE + 75]], 0.75, '#dee2e6', { c: '#dfe3e6', f: 6 });
  P('바닥 표시 카메라 자리 (테이프)', 'box', xc, F + 0.05, zL, 50, 0.1, 2.5, '#f08c00', { badge: '카메라 자리 · 매트 앞 끝에서 2.25m' });
  P('바닥 표시 거리 2.25m (테이프)', 'box', xc, F + 0.05, (zF + zL) / 2, 2.5, 0.1, dist - 2.5, '#f08c00', { dim: '거리 2.25m' });

  /* 찍히는 범위: 바닥과 벽에서 자른 모양. 화면 네 모서리로 나가는 사각뿔을 면마다 잘라요 */
  const th = Math.tan(rad(hf / 2)), tv = Math.tan(rad(vf / 2)), far = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => lens.clone().addScaledVector(fw.clone().addScaledVector(X, a * th).addScaledVector(up, b * tv), 900));
  const cut = (faces, n, d, lid) => {                       // n·v ≤ d 쪽만 남김. lid = 자른 면을 닫음
    const rim = [], out = faces.map(f => f.flatMap((a, i) => { const b = f[(i + 1) % f.length], u = n.dot(a) - d, v = n.dot(b) - d, r = u <= 1e-6 ? [a] : []; if (u * v < -1e-9) { const c = a.clone().lerp(b, u / (u - v)); rim.push(c); r.push(c); } return r; })).filter(f => f.length > 2);
    if (lid && rim.length > 2) { const c = rim.reduce((s, q) => s.add(q), V(0, 0, 0)).divideScalar(rim.length), a = rim[0].clone().sub(c).normalize(), b = n.clone().cross(a); rim.sort((p, q) => Math.atan2(p.clone().sub(c).dot(b), p.clone().sub(c).dot(a)) - Math.atan2(q.clone().sub(c).dot(b), q.clone().sub(c).dot(a))); out.push(rim.filter((q, i) => q.distanceTo(rim[(i + 1) % rim.length]) > 1e-3)); }
    return out;
  };
  const all = cut([...far.map((q, i) => [lens, q, far[(i + 1) % 4]]), far], neg(Y), -F - 0.5, true);
  const front = cut(all, neg(Z), -zF, false), inside = [[Z, zF, false], [neg(Z), -zB, true], [X, x1, true], [neg(X), -x0, true]].reduce((q, [n, d, lid]) => cut(q, n, d, lid), all);
  const o = P('촬영 범위 (55.3° × 42.9°)', 'box', xc, (F + yc) / 2, (zB + zL) / 2, 2, 2, 2, '#ffd43b', { op: 0.06 }), vs = [], fs2 = [...front, ...inside].map(f => f.map(q => { const t = [q.x - o.x, q.y - o.y, q.z - o.z].map(R), i = vs.findIndex(v => v.join() === t.join()); return i < 0 ? vs.push(t) - 1 : i; }));
  real(o, 'view_volume', [2, 2, 2]).shape.m = { v: vs.flat(), f: fs2 };

  /* 부분마다의 실제 크기: 3D의 「구역 치수」 표와 화면 글자가 읽어요. big = { u 재는 방향 (x 가로 · z 세로 · y 높이), a 방향 이름을 바꿀 때, m 모형 크기, t 설명, l 화면 글자의 마지막 줄, keep 고를 때 함께 또렷하게 남길 조각 }.
     숫자는 모두 위 상수에서 계산. 세로는 뒤 → 앞 방향이에요. */
  const part = (name, a, b, u, model, t, ex = {}) => zone(p, name, ...a, ...b, ex.c || '#f08c00', 0.06, { big: { u, m: model, t, ...(ex.l && { l: ex.l }), ...(ex.keep && { keep: ex.keep }), ...(ex.a && { a: ex.a }) } });
  objs.find(q => q.part === p && q.type === 'zone').big = { u: 'xzy', m: `${WB} × ${D} × ${SH / k}`, t: `모형 청정 구역을 ${k}배로 키운 안쪽 크기예요. 앞쪽과 천장은 비어 있어요.` };
  const top2 = F + SH, doorUp = WALK.h, wallNote = '벽 두께와 재료는 정하지 않았어요 (추정).';
  part('뒷벽', [x0, F, zB - wt], [x1, top2, zB], 'xy', `${WB} × ${SH / k}`, wallNote);
  part('왼쪽 벽', [x0 - wt, F, zB], [x0, top2, zF], 'zy', `${D} × ${SH / k}`, wallNote);
  part('오른쪽 벽 · 문 뒤', [x1, F, zB], [x1 + wt, top2, dz0], 'zy', `${dZ + z0} × ${SH / k}`, `뒷벽부터 문 구멍까지예요. 문을 넓혀서 모형의 ${k}배(${(dZ + z0) * k})보다 좁아요. ` + wallNote);
  part('오른쪽 벽 · 문 앞', [x1, F, dz1], [x1 + wt, top2, zF], 'zy', `${D - dZ - z0 - WALK.w} × ${SH / k}`, `문 구멍부터 앞쪽 끝까지예요. 문을 넓혀서 모형의 ${k}배(${(D - dZ - z0 - WALK.w) * k})보다 좁아요. ` + wallNote);
  part('오른쪽 벽 · 문 위', [x1, F + DH, dz0], [x1 + wt, top2, dz1], 'zy', `${WALK.w} × ${f(SH / k - doorUp)}`, `문을 키워서 모형의 ${k}배(${WALK.w * k} × ${f((SH / k - doorUp) * k)})와 달라요.`);
  part('에어샤워실 쪽 문 구멍', [x1, F, dz0], [x1 + wt, F + DH, dz1], 'zy', `${WALK.w} × ${WALK.h}`,
    `뒷벽에서 ${f(dz0 - zB)}, 앞쪽 끝에서 ${f(zF - dz1)} 떨어져 있어요. 모형 문을 ${k}배 하면 ${WALK.w * k} × ${WALK.h * k}이라 사람이 못 지나가요. 그래서 사람이 지나는 크기 ${DW} × ${DH}로 그렸어요 (높이는 추정). 모형의 문은 그대로예요.`, { l: `${k}배면 ${WALK.w * k} × ${WALK.h * k}` });
  FL.at.forEach(([fx, fz], i) => part('리턴 플랩 ' + (i + 1), [x0 + fx * k, F + 0.3, zB + (fz + z0) * k], [x0 + (fx + FL.w) * k, F + 0.8, zB + (fz + z0 + FL.d) * k], 'xz', `${FL.w} × ${FL.d}`,
    `바닥 구멍의 크기예요. 매트 왼쪽 끝에서 ${f(fx * k)}, 뒤쪽 끝에서 ${f((fz + z0) * k)} 떨어져 있어요. 구멍을 덮는 판은 사방 ${f(FL.gap * k)}씩 작은 ${f((FL.w - 2 * FL.gap) * k)} × ${f((FL.d - 2 * FL.gap) * k)}예요. 실제로 뚫지는 않고 매트에 그려요.`, { c: '#185FA5' }));
  part('매트 앞 끝 ~ 카메라 거리', [xc - 1.5, F, zF], [xc + 1.5, F + 0.6, zL], 'z', '', `매트 앞 끝에서 렌즈 바로 아래 바닥까지예요. 키 ${RIG.tall}cm인 사람이 매트 앞 끝부터 뒤 끝까지 어디에 서도 머리부터 발까지 화면에 들어오는 가장 가까운 거리예요 (6mm 렌즈, 높이 ${camH}, 여유 ${RIG.margin}°, 5cm 단위로 계산).`, { a: '거리', keep: '^(바닥 |사람|HQ|스탠드|촬영)' });
  part('카메라 높이', [xc + 8, F, zL - 0.5], [xc + 9, yc, zL + 0.5], 'y', `${camH / k}`, `바닥에서 렌즈 가운데까지예요. 모형 청정 구역의 높이 ${SH / k}을 ${k}배로 키운 값이에요. 아래로 ${tilt}° 숙여요.`, { keep: '^(바닥 |사람|HQ|스탠드|촬영)' });
}

/* ---------- 재료 ----------
   전자 부품은 위에서 real()로 실물 모양을 붙였고, 나머지는 여기서 이름을 보고 재료를 정해요 (위에서부터 처음 맞는 줄).
   o.color는 2D 도면 · 라벨 · 부품 목록의 색이라 그대로 두고, 3D에서만 재료 색으로 그려요. [이름, 모양, 색] */
const LOOKS = [
  [/^(벽 구멍|선 구멍|바닥 구멍|노즐 구멍|배기 그릴|투명 필름|확인 창 필름|처음 넣는 물|물 \(|서는 자리|촬영|채움 선|빨간 동그라미|서보 \d 혼|바닥 매트|ArUco|스탠드|바닥 표시|큰 문 테두리|연장선 묶는|USB-C 플러그)/, null],
  [/^호스 세로|^포트 →/, 'hose'],
  [/^노란 바탕판/, 'foam', '#ffd43b'],
  [/꼬치|^그릴 살|^받침대$|^가림판 기둥/, 'skewer'],
  [/^손잡이 왼쪽/, 'strap'], [/^찍찍이/, 'felt', '#3b3f45'],
  [/패킹 (앞|뒤|왼쪽|오른쪽)$|^스펀지/, 'sponge'],
  [/^외기 필터|^프리필터/, 'felt'], [/마스크 겉감/, 'felt', '#a9d3ee'],
  [/ㄴ자 앵글/, 'alu'], [/^얇은 철/, 'steel'], [/네오디뮴 자석/, 'disc_steel'], [/^고무자석/, 'ferrite'],
  [/^필름 처마/, 'film_bent'], [/^배수 니플/, 'rod_plain', '#e9ecef'],
  [/^(물받이 판|옆 턱|뒤 턱|막이판|앞판 \+|받침판 = |물받이 턱|안쪽 물받이|받침 쟁반|이슬 받이|물길)/, 'wetfoam'],
  [/^(레일|받침 기둥|기둥 \d|다리 \d|아래층 판|위층 판|미니 브레드보드 받침)/, 'plate'],
  [/^책상/, 'timber'], [/^(칸막이|프로파일 바닥판)/, 'plate'],
  [/./, 'foam']
];
objs.filter(o => !o.shape && o.type !== 'zone' && o.type !== 'cone').forEach(o => {
  let [, k, c] = LOOKS.find(q => q[0].test(o.name));
  if (!k) return;
  if (k === 'skewer' && o.type === 'box') k = 'timber';           // 눕혀 그린 꼬치
  if (o.tile) k = 'foam_tile';                                    // 그림에서만 나눈 한 장짜리 판: 조각 사이에 테를 두르지 않음
  real(o, k, [o.sx, o.sy, o.sz]);
  if (o.op <= 0.6) o.shape.g = 1;                                  // 속이 보이게 옅게 그리는 것
  if (c || k === 'plate') o.shape.c = c || o.color;
});

const out = process.argv[2] || __dirname + '/design.json';
/* 물체 하나에 한 줄: GitHub에서 무엇이 바뀌었는지 보이게 */
const head = JSON.stringify({ v: Number(REV.ver.replace(/\D/g, '')), rev: REV, hidden: [EXH] });
fs.writeFileSync(out, head.slice(0, -1) + ',"objects":[\n' + objs.map(o => JSON.stringify(o)).join(',\n') + '\n]}\n');
console.log(`${out}: ${REV.ver} · 물체 ${objs.length}개 · 부품 ${new Set(objs.map(o => o.part)).size}개`);
