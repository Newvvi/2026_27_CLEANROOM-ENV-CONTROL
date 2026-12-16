const fs = require('fs');
const THREE = require('three');
const objs = [];
let n = 0;
const R = v => Math.round(v * 100) / 100;
const C = {
  air: '#2b7bd6', water: '#1a9e6e', door: '#e8891c', stop: '#c92a2a', cold: '#8cc3ee', hot: '#f0907a',
  th: '#15aabf', pm: '#7a4fc4', dp: '#d6336c', ntc: '#f59f00', us: '#0b7285', opt: '#868e96', cam: '#222', servo: '#333',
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
function path(part, name, pts, d, color) { for (let i = 0; i < pts.length - 1; i++) seg(part, name + ' ' + (i + 1), pts[i], pts[i + 1], d, color); }
function ring(part, name, cx, y, cz, w, d, bar, h, color) {
  add(part, name + ' 앞', 'box', cx, y, cz + d / 2 - bar / 2, w, h, bar, color);
  add(part, name + ' 뒤', 'box', cx, y, cz - d / 2 + bar / 2, w, h, bar, color);
  add(part, name + ' 왼쪽', 'box', cx - w / 2 + bar / 2, y, cz, bar, h, d - 2 * bar, color);
  add(part, name + ' 오른쪽', 'box', cx + w / 2 - bar / 2, y, cz, bar, h, d - 2 * bar, color);
}
const T5 = Math.tan(5 * Math.PI / 180);

/* ---------- 치수 (cm) ---------- */
const WT = 40, WB = 26, D = 26, z0 = D / 2;
const hC = 6, hB = 30, hH = 2, hDist = 5, hFan = 2.5, hA = 35;
const yB0 = hC, yB1 = yB0 + hB;      // 6 ~ 36
const yH1 = yB1 + hH;                // 38
const yD1 = yH1 + hDist;             // 43
const yF1 = yD1 + hFan;              // 45.5
const yA1 = yF1 + hA;                // 80.5

/* ---------- 구역 (재질 표시) ---------- */
zone('구역', 'A 상류 챔버', 0, yF1, -z0, WT, yA1, z0, null, null, { dim: 'A 상류 챔버 40×26×35 · 포맥스 5T + 정면·오른쪽 아크릴' });
zone('구역', '분배 공간', 0, yH1, -z0, WB, yD1, z0, '#c9d9ee', null, { dim: '분배 26×26×5 · 포맥스 + 정면 아크릴' });
zone('구역', 'B 청정 구역', 0, yB0, -z0, WB, yB1, z0, '#b8d8f0', null, { dim: 'B 청정 구역 26×26×30 · 정면 아크릴 + 포맥스 · 실리콘 밀봉' });
zone('구역', 'C 하부 리턴', 0, 0, -z0, WB, hC, z0, null, null, { dim: 'C 리턴 26×26×6' });
zone('구역', 'D 에어샤워실', WB, yB0, -z0, WT, yB1, z0, '#e6d3b5', null, { dim: 'D 에어샤워 14×26×30 · 정면 아크릴 + 포맥스' });
zone('구역', 'D 먼지 받이 공간', WB, 0, -z0, WT, yB0, z0, '#e6d3b5', 0.1);

/* ---------- 모듈 경계 (패킹 + 버클) ---------- */
p = '0 모듈 경계 (패킹 · 버클 · 손잡이)';
var p;
ring(p, '하단↔중단 패킹', WT / 2, yB1, 0, WT, D, 0.8, 0.3, C.gasket);
ring(p, '중단↔상단 패킹', WT / 2, yF1, 0, WT, D, 0.8, 0.3, C.gasket);
[[4, yB1], [36, yB1], [4, yF1], [36, yF1]].forEach((c, i) => {
  add(p, '버클 앞 ' + (i + 1), 'box', c[0], c[1], z0 + 0.4, 1.6, 1.4, 0.6, '#212529');
  add(p, '버클 뒤 ' + (i + 1), 'box', c[0], c[1], -z0 - 0.4, 1.6, 1.4, 0.6, '#212529');
});
add(p, '손잡이 왼쪽', 'box', -0.6, 30, 3, 1, 1.2, 8, '#212529');
add(p, '손잡이 오른쪽', 'box', WT + 0.6, 33, 1, 1, 1.2, 8, '#212529');

/* 1 외기 흡입구: 필터 카세트 2cm + 바깥으로 열리는 문 */
p = '1 외기 흡입구 (필터 카세트 · 바깥으로 열림 · 서보 D26)';
ring(p, '카세트 틀', 33, yA1 - 1, 0, 12, 12, 1, 2, C.wood);
add(p, '외기 필터 (부직포 약 1cm)', 'box', 33, yA1 - 1, 0, 10, 1, 10, '#e9d8a6', { dim: '외기 필터 카세트 12×12×2' });
flap(p, '외기 문 (바깥으로)', 27, yA1, 0, 12, 12, 30);
add(p, '문틀 턱 (안쪽)', 'box', 38.6, yA1 - 0.3, 0, 0.8, 0.6, 10, C.stop);
add(p, '서보', 'box', 33, yA1 + 1.2, -8.5, 3.2, 2.2, 1.6, C.servo);

/* 2 재순환 주름관 */
p = '2 재순환 주름관 Ø50 (보류)';
add(p, '관 아래', 'cyl', -1.5, 3, -6, 5, 3, 5, C.air, { rz: 90, op: 0.55 });
add(p, '관 세로', 'cyl', -3, 40.5, -6, 5, 75, 5, C.air, { op: 0.55, dim: '주름관 Ø5 × 약 80' });
add(p, '관 위', 'cyl', -1.5, 78, -6, 5, 3, 5, C.air, { rz: 90, op: 0.55 });

/* 3 프리필터 서랍 (틀 2cm + 부직포 1cm) */
p = '3 프리필터 서랍 (틀 2 · 부직포 1)';
ring(p, '서랍 틀', WT / 2, 76.5, 0, WT - 1, D - 1, 1, 2, C.wood);
add(p, '프리필터 부직포', 'box', WT / 2, 76.5, 0, WT - 3, 1, D - 3, '#f3e9c6', { dim: '프리필터 서랍 39×25×2' });
add(p, '손잡이', 'box', WT / 2, 76.5, z0 + 0.5, 6, 0.8, 1, C.servo);

/* 4 제습 키트 + 덧판 */
p = '4 제습 키트 (냉각면 안 · 핀 세로 · 실측 참고)';
const yk4 = 68;
/* 실측 참고(키트 미확정): 냉각 방열판 핀 9장 · 간격 약 5mm · 핀 높이 1.25 · 핀 폭 4.6 · 바닥판 3.9 · 고정 탭 1.3 */
function coldSink(g, baseX, dirX, yc) {
  add(g, '냉각 방열판 바닥판', 'box', baseX, yc, 0.3, 0.4, 3.9, 5.7, C.cold, { dim: '냉각 방열판 바닥 3.9 × 5.7 (탭 포함 · 실측 참고)' });
  for (let i = 0; i < 9; i++) add(g, '방열판 핀 ' + (i + 1), 'box', baseX + dirX * (0.2 + 0.625), yc, -2.0 + i * 0.5, 1.25, 4.6, 0.07, C.cold, i === 0 ? { dim: '핀 9장 · 간격 약 5mm · 높이 1.25 (실측 참고)' } : {});
}
coldSink(p, 39.4, -1, yk4);
add(p, '펠티어 12706', 'box', 39.8, yk4, 0, 0.4, 4, 4, '#222');
add(p, '키트 단열 스펀지 (포함)', 'box', 39.8, yk4, 0, 0.4, 6.5, 6.5, '#fff3bf', { op: 0.85, dim: '키트 스펀지 약 6.5×6.5 (두께는 실물 확인)' });
add(p, '알루미늄 덧판 (TEC 자리 뚫기)', 'box', WT + 0.15, yk4, 0, 0.3, 12, 12, C.alu);
add(p, '큰 방열판 바닥 (밖)', 'box', 40.5, yk4, 0, 0.4, 9.7, 9.7, C.hot, { dim: '큰 방열판 9.7×9.7 · 핀 약 2.5 (실측 참고)' });
add(p, '큰 방열판 핀 (약 30장)', 'box', 41.95, yk4, 0, 2.5, 9.7, 9.7, C.hot, { op: 0.8, dim: '핀 간격 약 3mm' });
add(p, '방열팬 + 하우징 (밖)', 'box', 44.7, yk4, 0, 3, 9.2, 9.2, '#e9e4c8', { dim: '팬 하우징 9.2×9.2×3 (실측 참고)' });

/* 4-1 제습 통로 (아크릴 2T · 바람 일부만 천천히 통과) */
p = '4-1 제습 통로 (아크릴 2T · 공기 일부만 천천히)';
zone(p, '제습 통로', 33.5, 64.9, -5, 39.9, 73.5, 5, '#d0ebff', 0.35, { dim: '제습 통로 6.4×10×8.6 · 아크릴 2T' });
add(p, '입구 조절판 (수동)', 'box', 35, 73.65, 0, 3, 0.3, 10, '#868e96', { dim: '입구 조절판 (밀어서 크기 조절)' });
/* 4-3 통로 입구 칼라 (스펀지) · 프리필터 서랍과 통로 사이 간격 막기 */
p = '4-3 통로 입구 칼라 (스펀지 · 서랍을 뺄 때 걸리지 않게 1.7cm 띄움)';
add(p, '칼라 앞', 'box', 36.7, 74.5, 4.85, 6.4, 2.0, 0.3, '#fff3bf', { op: 0.85, dim: '입구 칼라 6.4×10×2 (스펀지)' });
add(p, '칼라 뒤', 'box', 36.7, 74.5, -4.85, 6.4, 2.0, 0.3, '#fff3bf', { op: 0.85 });
add(p, '칼라 왼쪽', 'box', 33.65, 74.5, 0, 0.3, 2.0, 10, '#fff3bf', { op: 0.85 });
add(p, '칼라 오른쪽', 'box', 39.75, 74.5, 0, 0.3, 2.0, 10, '#fff3bf', { op: 0.85 });

/* 5 막이판 서랍 (5° · 앞쪽 배수) */
p = '5 막이판 서랍 (5° · 제습 통로 바닥 · 앞쪽으로 배수)';
const dz0 = -9.5, dz1 = 12, dL = dz1 - dz0, dzc = (dz0 + dz1) / 2, dyc = 62.5;
const yAt = z => dyc - T5 * (z - dzc);
add(p, '물받이 판', 'box', 32.8, dyc, dzc, 13.6, 0.4, dL, '#ced4da', { rx: 5, dim: '서랍 13.6×21.5 · 5°' });
add(p, '옆 턱 (왼쪽)', 'box', 26.2, dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '옆 턱 (오른쪽)', 'box', 39.4, dyc + 0.8, dzc, 0.4, 1.2, dL, '#ced4da', { rx: 5 });
add(p, '뒤 턱', 'box', 32.8, yAt(dz0) + 0.8, dz0, 13.6, 1.2, 0.4, '#ced4da');
add(p, '막이판 (물방울 차단)', 'box', 27, dyc + 3, dzc, 0.4, 5, dL - 1, '#adb5bd', { rx: 5 });
add(p, '앞판 + 손잡이', 'box', 32.8, yAt(dz1) + 0.4, z0 + 0.25, 14.6, 3.5, 0.5, '#ced4da');
add(p, '배수 니플', 'cyl', 38.2, yAt(dz1) - 0.3, z0 + 1.2, 0.8, 2, 0.8, C.water, { rx: 90 });
p = '5-1 서랍 레일 · 기둥';
add(p, '레일 (오른쪽 벽)', 'box', 39.7, dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
add(p, '레일 (왼쪽)', 'box', 26.6, dyc - 0.45, dzc, 0.6, 0.5, dL, C.rail, { rx: 5 });
[-8, 10.5].forEach((z, i) => {
  const top = yAt(z) - 0.7;
  add(p, '받침 기둥 ' + (i + 1), 'box', 26.6, (yF1 + top) / 2, z, 0.8, top - yF1, 0.8, C.rail, i === 0 ? { dim: '기둥 0.8×0.8' } : {});
});

/* 6 응결수 병 */
p = '6 응결수 병 500ml + 호스';
const nz = z0 + 2.2, ny = yAt(dz1) - 0.3;
path(p, '배수 호스', [[38.2, ny, nz], [47, ny, nz], [47, 21, nz], [47, 21, 11]], 0.6, C.water);
add(p, '생수병 500ml', 'cyl', 47, 8, 11, 6.5, 20, 6.5, C.bottle, { op: 0.75, dim: '500ml 병 Ø6.5×21' });
add(p, '뚜껑', 'cyl', 47, 18.6, 11, 3, 1.2, 3, '#4dabf7');

/* 7 재가열 키트 (뒤집어 설치) + 덧판 */
p = '7 재가열 키트 (뒤집어 설치 · 덧판 · 실측 참고)';
const yk7 = 53;
add(p, '큰 방열판 바닥 (가열 · 안)', 'box', 39.4, yk7, 0, 0.4, 9.7, 9.7, C.hot, { dim: '큰 방열판 9.7×9.7 · 핀 약 2.5 (실측 참고)' });
add(p, '큰 방열판 핀 (약 30장)', 'box', 37.95, yk7, 0, 2.5, 9.7, 9.7, C.hot, { op: 0.8 });
add(p, '방열팬 + 하우징 (안)', 'box', 35.2, yk7, 0, 3, 9.2, 9.2, '#e9e4c8', { dim: '팬 하우징 9.2×9.2×3 (실측 참고)' });
add(p, '펠티어 12706', 'box', 39.8, yk7, 0, 0.4, 4, 4, '#222');
add(p, '키트 단열 스펀지 (포함)', 'box', 39.8, yk7, 0, 0.4, 6.5, 6.5, '#fff3bf', { op: 0.85 });
add(p, '알루미늄 덧판 (TEC 자리 뚫기)', 'box', WT + 0.15, yk7, 0, 0.3, 10, 10, C.alu);
add(p, '작은 방열판 바닥 (밖)', 'box', 40.5, yk7, 0.3, 0.4, 3.9, 5.7, C.cold);
for (let i = 0; i < 9; i++) add(p, '작은 방열판 핀 ' + (i + 1), 'box', 41.325, yk7, -2.0 + i * 0.5, 1.25, 4.6, 0.07, C.cold);

/* 9 가습실 */
p = '9 가습실 (기화식 · 아크릴 2T · 벽 받침)';
const hx0 = 0.5, hx1 = 14, hy0 = 57, hy1 = 69, hz = 11;
zone(p, '가습실 벽', hx0, hy0, -hz, hx1, hy1, hz, '#a8dcc6', 0.3, { dim: '가습실 13.5×22×12' });
add(p, '트레이', 'box', 7.9, hy0 + 1.1, 0, 10.2, 2.2, 11, '#a8dcc6', { dim: '트레이 10.2×11 · 심지 폭 10 (팬 8cm에 맞춤)' });
[3.6, 5.8, 8].forEach((x, i) => add(p, '심지 ' + (i + 1), 'box', x, hy0 + 4.2, 0, 0.5, 5, 10, C.water));
[-4.5, 4.5].forEach((z, i) => {
  add(p, 'ㄴ 받침 ' + (i + 1) + ' (가로)', 'box', 5, hy0 - 0.3, z, 9, 0.6, 1.5, C.rail);
  add(p, 'ㄴ 받침 ' + (i + 1) + ' (벽)', 'box', 0.8, hy0 - 2.8, z, 0.6, 5, 1.5, C.rail);
});
/* 8 가습실 문: 바깥으로 열림 · 문틀 턱은 안쪽 */
p = '8 가습실 문 (위쪽 경첩 · 바깥으로 열림 · 공기 유도판 · 서보 D30)';
/* 열림구 y 58~66 · z ±5 / 문판 12(z)×10(높이) · 경첩 = 위쪽 y 67 · 열림 40°(수직 기준) → 팬 바람이 문판에 부딪혀 아래(팬 판 · 청정 구역 쪽)로 꺾임 */
const dHinge = [14.5, 67.0], dOpen = 40, dLen = 10, dr = dOpen * Math.PI / 180;
add(p, '문판 (열림 40°)', 'box', dHinge[0] + (dLen / 2) * Math.sin(dr), dHinge[1] - (dLen / 2) * Math.cos(dr), 0, 0.5, dLen, 12, C.door, { rz: dOpen, dim: '문 12×10 · 위쪽 경첩 · 열림 40°' });
add(p, '문틀 턱 (위 · 안쪽)', 'box', 13.7, 66.3, 0, 0.4, 0.6, 10.6, C.stop);
add(p, '문틀 턱 (아래 · 안쪽)', 'box', 13.7, 57.7, 0, 0.4, 0.6, 10.6, C.stop);
[-5.3, 5.3].forEach((z, i) => add(p, '문틀 턱 (옆 ' + (i + 1) + ' · 안쪽)', 'box', 13.7, 62, z, 0.4, 8, 0.6, C.stop));
add(p, '서보 (경첩 축)', 'box', 14.9, 68.2, -7.2, 2.2, 2.2, 3.2, C.servo);
p = '8-1 가습 공기 흐름 (참고 · 숨겨도 돼요)';
add(p, '팬 바람 (가로)', 'cyl', 16.4, 62, 0, 0.5, 3.6, 0.5, C.air, { rz: 90, op: 0.7 });
add(p, '화살촉', 'cone', 18.6, 62, 0, 1.6, 1.4, 1.6, C.air, { rz: -90, op: 0.7 });
add(p, '꺾인 바람 (아래)', 'cyl', 19.4, 56, 0, 0.5, 9, 0.5, C.air, { op: 0.7 });
add(p, '화살촉', 'cone', 19.4, 50.8, 0, 1.6, 1.4, 1.6, C.air, { rz: 180, op: 0.7 });
p = '10 가습실 5V 팬 (80mm 이중볼베어링 · CNT-OFM100)';
add(p, '5V 팬 80×80×20', 'box', 1.5, 61.5, 0, 2, 8, 8, '#1f5fb0', { dim: '5V 팬 80×80×20 (이중볼베어링)' });
add(p, '날개', 'cyl', 1.5, 61.5, 0, 7.2, 2.1, 7.2, '#5fa0e8', { rz: 90 });

/* 11 급수병 */
p = '11 급수병 500ml (거꾸로 · 수위 자동 유지)';
const bx = -6, bz = 8;
add(p, '선반', 'box', -5, 56.2, bz, 9, 0.6, 9, C.wood, { dim: '선반 9×9' });
add(p, '선반 받침', 'box', -0.8, 53.6, bz, 0.6, 4.6, 1.2, C.rail);
add(p, '급수 컵', 'cyl', bx, 58, bz, 7, 3, 7, '#e9ecef', { op: 0.85 });
add(p, '병 목', 'cyl', bx, 59.5, bz, 2.8, 3, 2.8, C.bottle, { op: 0.8 });
add(p, '생수병 500ml (거꾸로)', 'cyl', bx, 70, bz, 6.5, 18, 6.5, C.bottle, { op: 0.75, dim: '500ml 병 Ø6.5×21' });
add(p, '병 고정 링', 'cyl', bx, 72, bz, 7.4, 1.2, 7.4, C.rail, { op: 0.8 });
add(p, '고정 링 팔', 'box', -1.4, 72, bz, 2.6, 0.8, 1, C.rail);
path(p, '급수 호스', [[-2.6, 58.1, bz], [2.0, 58.1, bz], [2.0, 58.1, 5], [2.9, 58.1, 5]], 0.6, C.water);

/* 12 팬 판 · 14 HEPA (틀 사이에 끼우는 2cm 층) */
p = '12 팬 판 · P12 Pro ×2';
add(p, '팬 판 (포맥스 5T)', 'box', WB / 2, yD1 + 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#d5d9de', { dim: '팬 판 25.6×25.6' });
[WB / 2 - 6.3, WB / 2 + 6.3].forEach((x, i) => {
  add(p, 'P12 Pro ' + (i + 1), 'box', x, yD1 + hFan / 2, 0, 12, hFan, 12, '#1f5fb0', i === 0 ? { dim: 'P12 Pro 12×12×2.5' } : {});
  add(p, '날개 ' + (i + 1), 'cyl', x, yD1 + hFan / 2, 0, 11, hFan + 0.1, 11, '#5fa0e8');
});
p = '14 HEPA (H12 표기 · 원단 1cm · 위아래 틀로 고정)';
ring(p, '아래 틀', WB / 2, yB1 + 0.25, 0, WB, D, 1, 0.5, C.wood);
add(p, 'HEPA 시트', 'box', WB / 2, yB1 + 1, 0, 25, 1, 25, '#9b7fd4', { dim: 'HEPA 층 26×26×2 (원단 1)' });
ring(p, '위 틀 + 패킹', WB / 2, yH1 - 0.25, 0, WB, D, 1, 0.5, C.wood);

/* 15 안쪽 자동문: 청정 구역 쪽으로 열림 · 문틀 턱은 에어샤워실 쪽 */
p = '15 안쪽 자동문 (청정 구역 쪽으로 · 서보 D28)';
const dH = 16, dY = yB0 + dH / 2;
wallDoor(p, '문', WB, dY, -5, 10, dH, -1, 25, { dim: '문 10×16' });
doorLip(p, WB, +1, -5, 10, yB0, dH);
add(p, '서보', 'box', WB - 1.2, yB0 + dH + 1.5, -4, 1.6, 2.2, 3.2, C.servo);

/* 16 리턴 플랩 ×3 (앞쪽 통로 바닥 · 청정 구역 쪽으로 열림) */
p = '16 리턴 플랩 ×3 (청정 구역 쪽으로 · 서보 D27 · D38 · D39)';
[3, 10.5, 18].forEach((x, i) => {
  flap(p, '플랩 ' + (i + 1), x, yB0, 6.5, 5, 5, 25, i === 0 ? { dim: '플랩 5×5' } : {});
  add(p, '문틀 턱 ' + (i + 1), 'box', x + 4.6, yB0 - 0.5, 6.5, 0.8, 0.6, 5, C.stop);
});

/* 17 바깥문: 에어샤워실 쪽으로 열림 · 문틀 턱은 바깥 */
p = '17 바깥문 (에어샤워실 쪽으로 · 서보 D29)';
wallDoor(p, '문', WT, dY, -5, 10, dH, -1, 25, { dim: '문 10×16' });
doorLip(p, WT, +1, -5, 10, yB0, dH);
add(p, '서보', 'box', WT - 1.2, yB0 + dH + 1.5, -4, 1.6, 2.2, 3.2, C.servo);
add('18 RFID (바깥문 옆)', 'RFID RC522', 'box', WT + 0.45, yB0 + 10, 8.8, 0.4, 6, 4, C.pm, { badge: 'RFID', dim: 'RFID 6×4' });

/* 19 에어샤워 바닥 격자 */
p = '19 에어샤워실 바닥 격자 + 먼지 받이 서랍';
for (let i = 0; i < 5; i++) add(p, '격자 가로 ' + (i + 1), 'box', 33, yB0 - 0.25, -10.4 + i * 5.2, 13.6, 0.5, 0.5, '#6c757d', i === 0 ? { dim: '격자 바닥 14×26' } : {});
for (let i = 0; i < 4; i++) add(p, '격자 세로 ' + (i + 1), 'box', 27.6 + i * 3.6, yB0 - 0.25, 0, 0.5, 0.5, 25.6, '#6c757d');
add(p, '먼지 받이 서랍', 'box', 33, 1, 0, 13, 1.6, 24, '#ced4da');
add(p, '서랍 손잡이', 'box', 33, 1, z0 + 0.5, 5, 0.8, 1, C.servo);

/* 20 에어샤워 팬 */
p = '20 에어샤워 팬 P12 Pro (문 높이 · 12/02)';
add(p, 'P12 Pro', 'box', 33, dY, -z0 + 1.3, 12, 12, 2.5, '#1f5fb0', { op: 0.6, dim: 'P12 Pro 12×12×2.5' });
add(p, '날개', 'cyl', 33, dY, -z0 + 1.3, 11, 2.6, 11, '#5fa0e8', { rx: 90, op: 0.6 });

/* 21 바닥 타공판 + 다리 */
p = '21 바닥 타공판 (기압 조절) + 받침 다리';
add(p, '타공판', 'box', WB / 2, 0.25, 0, WB - 0.4, 0.5, D - 0.4, '#adb5bd', { dim: '타공판 25.6×25.6' });
for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++)
  add(p, '구멍 ' + (i * 4 + j + 1), 'cyl', 4 + i * 6, 0.3, -9 + j * 6, 1.2, 0.62, 1.2, '#343a40');
[[1, -12], [1, 12], [39, -12], [39, 12]].forEach((c, i) => add(p, '다리 ' + (i + 1), 'box', c[0], -1, c[1], 2, 2, 2, C.servo, i === 0 ? { dim: '다리 높이 2' } : {}));

/* 22 카메라 */
p = '22 관제 카메라 OV5647 #1 (입구 · 장비 관제 영상 · 감지 없음 · 12/16)';
const cam = new THREE.Vector3(1.6, 33.5, -11.4), target = new THREE.Vector3(WB, 13, 2);
const dir = target.clone().sub(cam).normalize();
add(p, '카메라 보드', 'box', cam.x - 0.3, cam.y, cam.z, 0.4, 2.5, 2.4, C.cam, { badge: '카메라' });
const L = 24, rad = Math.tan(27 * Math.PI / 180) * L;
const cc = cam.clone().add(dir.clone().multiplyScalar(L / 2));
const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().negate());
const eu = new THREE.Euler().setFromQuaternion(q, 'XYZ');
add(p, '촬영 범위 (약 54°)', 'cone', cc.x, cc.y, cc.z, rad * 2, L, rad * 2, '#ffd43b', { op: 0.12, rx: eu.x * 180 / Math.PI, ry: eu.y * 180 / Math.PI, rz: eu.z * 180 / Math.PI });

/* 23 제어부 · 24 케이블 관통부 */
zone('23 제어부 (상자 밖 · 물과 떨어뜨림)', '퓨즈 박스 · MOSFET · 아두이노 · 파이', 46, -2, -24, 58, 6, -12, '#999999', 0.2, { dim: '제어부' });
add('24 케이블 관통부 (B 뒷벽 · 그로밋 + 실리콘)', '관통부', 'box', 13, 27, -z0 - 0.3, 8, 3, 0.6, '#343a40', { dim: '케이블 관통부 8×3' });

/* ---------- 미니어처 반도체 클린룸 (선택 · 장식) ---------- */
const MD = { op: 0.95 };
p = 'M1 노광기 (포토 · 노란 조명)';
add(p, '노광기', 'box', 4.5, yB0 + 4, -9.5, 7, 8, 5, '#f8f9fa', Object.assign({ dim: '장비 7×5×8' }, MD));
add(p, '노란 조명 (RGB LED)', 'box', 4.5, yB0 + 8.3, -9.5, 4, 0.5, 2, '#ffd43b');
add(p, 'FOUP', 'box', 4.5, yB0 + 2.6, -6.4, 1.8, 1.8, 1.8, '#495057');
p = 'M2 식각기';
add(p, '식각기', 'box', 13, yB0 + 3.5, -9.5, 7, 7, 5, '#e9ecef', MD);
add(p, 'FOUP', 'box', 13, yB0 + 2.6, -6.4, 1.8, 1.8, 1.8, '#495057');
p = 'M3 증착기';
add(p, '증착기', 'box', 21.5, yB0 + 4.5, -9.5, 6, 9, 5, '#dee2e6', MD);
add(p, 'FOUP', 'box', 21.5, yB0 + 2.6, -6.4, 1.8, 1.8, 1.8, '#495057');
p = 'M4 OHT 레일 + FOUP 운반';
add(p, 'OHT 레일', 'box', 13, yB1 - 2, -6, 23, 0.4, 0.6, '#adb5bd', { dim: 'OHT 레일 (얇게 · 하강 기류 방해 최소)' });
[4, 22].forEach((x, i) => add(p, '걸이 ' + (i + 1), 'box', x, yB1 - 1, -6, 0.3, 2, 0.3, '#adb5bd'));
add(p, '운반 중 FOUP', 'box', 9, yB1 - 3.4, -6, 1.8, 1.8, 1.8, '#495057');
p = 'M5 방진복 작업자 (1:24)';
[[16.5, 3.5], [8, 3]].forEach((c, i) => {
  add(p, '몸 ' + (i + 1), 'cyl', c[0], yB0 + 2.8, c[1], 2, 5.6, 1.4, '#ffffff');
  add(p, '머리 ' + (i + 1), 'sph', c[0], yB0 + 6.4, c[1], 1.5, 1.5, 1.5, '#e7f5ff');
});

/* ---------- 센서 ---------- */
const S = (part, name, x, y, z, sx, sy, sz, color, badge, extra) => add(part, name, 'box', x, y, z, sx, sy, sz, color, Object.assign({ badge }, extra || {}));
S('S1 온습도 · 청정 위 (DHT11 · HEPA 바로 아래 공급 공기)', 'DHT11', 1.2, 31, 4, 0.6, 2.2, 1.6, C.th, '온습1');
S('S2 온습도 · 청정 작업 높이 (DHT11)', 'DHT11', 13, 21.5, 1, 1.6, 2.2, 0.6, C.th, '온습2');
S('S3 온습도 · 청정 아래 리턴 근처 (DHT11)', 'DHT11', 24.8, 9.5, 9, 0.6, 2.2, 1.6, C.th, '온습3');
S('S4 온습도 · 에어샤워실 (DHT11)', 'DHT11', 39.2, 30, 9, 0.6, 2.2, 1.6, C.th, '온습4');
S('S5 온습도 · 외부 (DHT11)', 'DHT11', WT + 0.5, 30, -8, 0.6, 2.2, 1.6, C.th, '온습5 외부');
S('S6 온습도 · 공기 정화부 (DHT11)', 'DHT11', 22, yF1 + 2, 11.5, 1.6, 2.2, 0.6, C.th, '온습6');
p = 'S7 먼지 1 · 청정 작업 높이 (PM-G7)';
S(p, 'PM-G7', 13, 17, 1, 4.8, 1.2, 3.7, C.pm, '먼지1', { dim: 'PM-G7 4.8×3.7×1.2' });
add(p, '받침대', 'cyl', 13, (yB0 + 16.4) / 2, 1, 0.5, 16.4 - yB0, 0.5, '#888');
S('S8 먼지 2 · 바깥 벽 (PPD42NS · 세워서)', 'PPD42NS', -1.2, 20, 8, 2.2, 5.9, 4.5, C.pm, '먼지2 외부', { dim: 'PPD42NS 5.9×4.5×2.2' });
p = 'S9 차압 · B 뒷벽 밖 (SDP810)';
S(p, 'SDP810', 19, 20, -z0 - 1.4, 3.2, 1.8, 1.8, C.dp, '차압');
seg(p, '포트 → 청정 구역 (뒷벽 중간 높이)', [19, 20, -z0 - 0.5], [19, 20, -z0 + 1], 0.36, C.dp);
seg(p, '포트 → 실내', [19, 20, -z0 - 2.3], [19, 20, -z0 - 5], 0.36, C.dp);
S('S10 초음파 · 에어샤워실 (12/02)', 'HC-SR04', 33, dY, z0 - 0.8, 4.5, 2, 1.5, C.us, '초음파', { op: 0.7 });
S('S11 NTC · 제습 냉각판 바닥', 'NTC', 39.0, yk4 - 1.2, 2.9, 0.6, 0.6, 0.6, C.ntc, 'NTC1');
S('S12 NTC · 재가열 방열판', 'NTC', 39.0, yk7 - 4.3, 3.8, 0.6, 0.6, 0.6, C.ntc, 'NTC2');
S('S13 MQ-135 ① 외기 흡입구 옆 (A2)', 'MQ-135', 22, yA1 + 1.1, -8, 3.2, 2.2, 2, C.mq, 'MQ① 외기', { dim: 'MQ-135 3.2×2' });
S('S14 MQ-135 ② 바깥문 옆 (A3)', 'MQ-135', WT + 1.1, 26, 10.5, 2.2, 3.2, 2, C.mq, 'MQ② 바깥문');
S('S15 MQ-135 ③ 실내 기준 (A4)', 'MQ-135', -15, -0.9, 18, 3.2, 2.2, 2, C.mq, 'MQ③ 실내');
S('S16 BH1750 조도 (선택)', 'BH1750', 36, yB1 - 0.2, 10, 3.2, 0.4, 1.5, C.opt, '선택 조도', { op: 0.65, dim: 'BH1750 3.2×1.5' });

/* 25 카메라 리본 경로 (12/16 · 확인 필요): 카메라 → B 뒷벽 관통부(24) → 제어부(23) 파이
   결정 23은 세트 30cm 리본을 쓰기로 했지만, 이 경로는 제어부 안 길이를 빼고도 30cm보다 길어요 → 결정 34 💡 */
{
  const rp = [[1.3, 32.2, -11.4], [1.3, 27, -12.7], [13, 27, -12.7], [13, 27, -14.2], [47, 27, -14.2], [47, 6, -14.2]];
  let len = 0;
  for (let i = 0; i < rp.length - 1; i++) len += new THREE.Vector3(...rp[i]).distanceTo(new THREE.Vector3(...rp[i + 1]));
  p = '25 카메라 리본 경로 (CSI · 직선 약 ' + Math.round(len) + 'cm · 세트 30cm로는 부족 · 확인 필요)';
  for (let i = 0; i < rp.length - 1; i++)
    seg(p, '리본 ' + (i + 1), rp[i], rp[i + 1], 0.35, '#e64980', i === 0 ? { dim: 'CSI 리본 경로 직선 약 ' + Math.round(len) + 'cm (3D 좌표 계산값 · 굽힘 · 여유 · 제어부 안 길이 제외)' } : {});
}

const doc = { v: 35, objects: objs, hidden: [] };
fs.writeFileSync('seed.json', JSON.stringify(doc));
console.log('objects', objs.length, 'parts', new Set(objs.map(o => o.part)).size, 'H', yA1);
