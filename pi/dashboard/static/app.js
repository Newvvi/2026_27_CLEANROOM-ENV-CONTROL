/* 클린룸 관제 화면 S1 — 빌드 없음 · 외부 라이브러리 없음.
   데이터: GET /api/state (처음 · 끊겼을 때 2초마다) + WebSocket /ws (실시간) · 추세는 /api/trend.
   화면 4단계 (ISA-101): L1 한눈에 · L2 구역 · L3 추세 · L4 진단 + 모든 화면 위 경보 띠 (ISA-18.2).
   서버가 조작마다 권한(perms)을 다시 검사해요 — 여기서 버튼을 숨기는 건 보기 편하게 하려는 것뿐이에요. */
"use strict";

// ───────────────────────── 도구 ─────────────────────────
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nowS = () => Date.now() / 1000;
const CLOCK_SRC = { assumed: "가정 · NTP 모름", ntp: "NTP", browser: "이 기기 시각", browser_dry_run: "이 기기 시각 · 시험", unsynced: "못 맞춤" };
const clockSrc = (x) => CLOCK_SRC[x] || x || "—";
const STALE_S = 5;          // tel이 이만큼 안 오면 "오래됨" (경보 stale_* 와 같은 5초)
const HB_STALE_S = 4;       // hb 1초 주기 → 4초 넘게 없으면 끊김으로 보여 줌
const SVC_STALE_S = 16;     // 서비스 상태는 5초마다 → 16초 넘게 없으면 "응답 없음"

const UNIT = { C: "°C", "ug/m3": "µg/m³" };
const DEC = { Pa: 1, C: 1, "%": 0, "ug/m3": 1, rpm: 0, cm: 1, adc: 0, s: 0 };
const MODE = { auto: "자동", manual: "수동", estop: "비상 정지" };
const LINK = { closed: "포트 닫힘", waiting_hello: "hello 기다림", online: "연결됨", offline: "끊김", version_mismatch: "형식 버전 다름" };
const ASTATE = { unack: "미확인", acked: "확인됨", rtn_unack: "복귀 · 미확인", normal: "정상" };
const PHASE = {
  idle: "대기", in_open1: "들어옴 ① 바깥문 열림", in_close1: "들어옴 ② 바깥문 닫힘", in_blow: "들어옴 ③ 분사",
  in_open2: "들어옴 ④ 안쪽 문 열림", in_close2: "들어옴 ⑤ 안쪽 문 닫힘", out_open2: "나감 ① 안쪽 문 열림",
  out_close2: "나감 ② 안쪽 문 닫힘", out_open1: "나감 ③ 바깥문 열림", out_close1: "나감 ④ 바깥문 닫힘",
  drain: "비우기 ① 바깥문 열어 둠", drain_close: "비우기 ② 문 닫고 안 확인",
  fault: "멈춤 ① 문 · 센서 확인 필요", fault_close: "멈춤 ② 다시 닫아 봄",
};
const DOOR = { closed: "■ 닫힘", open: "□ 열림", moving: "◧ 움직임", ajar: "◪ 덜 닫힘" };
const WHY = {
  bad_mode: "지금 모드에서 안 됨", estop: "비상 정지 중 (reset만 됨)", busy: "출입 순서가 도는 중이거나 안에 사람이 있음",
  interlock: "두 문이 동시에 열리게 됨", range: "범위 밖 값", unknown_k: "모르는 키", unknown_op: "모르는 명령",
  not_ready: "아직 준비되지 않음 (들어가기: 차압 · 먼지 / 리셋: 위험 원인이 남음)",
  sensor: "에어샤워 거리 센서 값이 없음", door: "문이 끝까지 닫히지 않음", offline: "메가 연결 끊김", no_response: "메가 응답 없음",
  queue_full: "명령 줄이 가득 참", version_mismatch: "메가 형식 버전이 달라 막음", mega_reboot: "메가가 다시 시작됨",
  stop: "collector 멈춤", access_offline: "출입(access) 서비스가 꺼져 있음", p1_no_shelve: "높음(1) 경보는 보류할 수 없어요",
  reason_required: "사유를 적어 주세요", role_required: "역할이 부족해요 (엔지니어만)", login_required: "로그인이 필요해요",
  too_long: "보류 시간이 너무 길어요", ntp_synced: "NTP로 이미 맞춰져 있어요", too_soon: "잠시 뒤 다시", helper_failed: "시각 도우미 실행 실패",
};
const OPNAME = { mode: "모드", sp: "목표값", set: "수동 조작", estop: "정지 요청", reset: "리셋", enter: "들어가기 순서", exit: "나가기 순서", clear: "비었음 확인" };

const S = {
  tel: {}, rx: {}, hb: null, hbRx: 0, link: null, hello: null, alarms: null, access: null, clock: null,
  services: {}, svcRx: {}, events: [], vision: {}, visRx: {}, me: { role: "viewer", perms: [], login_enabled: true },
  clockStatus: null, skew: 0, lastMsg: 0,
};
const readyText = (v) => (v === true ? "● 준비됨" : v === false ? "○ 준비 중 (차압 · 먼지)" : "—");
let CH = {};       // tag → 채널 (이름 · 단위)
let Z = null;      // zones.json
let wsUp = false;

function fmtTime(ts, withDate) {
  if (ts == null) return "—";
  const d = new Date(ts * 1000), p2 = (n) => String(n).padStart(2, "0");
  const t = `${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;  // 24시간 · 이 기기 시간대
  return withDate ? `${d.getMonth() + 1}/${d.getDate()} ${t}` : t;
}
function fmtAge(s) {
  if (s == null || !isFinite(s)) return "—";
  if (s < 60) return `${s.toFixed(s < 10 ? 1 : 0)}초`;
  if (s < 3600) return `${Math.floor(s / 60)}분 ${Math.floor(s % 60)}초`;
  if (s < 86400) return `${Math.floor(s / 3600)}시간 ${Math.floor((s % 3600) / 60)}분`;
  return `${Math.floor(s / 86400)}일 ${Math.floor((s % 86400) / 3600)}시간`;
}
function fmtBytes(b) {
  if (b == null) return "—";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
  return `${b.toFixed(i ? 1 : 0)} ${u[i]}`;
}
function toast(msg, ms = 4500) {
  const d = document.createElement("div");
  d.textContent = msg;
  $("toast").prepend(d);
  setTimeout(() => d.remove(), ms);
}
async function api(method, path, body) {
  try {
    const res = await fetch(path, {
      method, credentials: "same-origin",
      headers: body !== undefined ? { "Content-Type": "application/json" } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (res.status === 401 && path !== "/api/login") { S.me = { ...S.me, role: "viewer", perms: [], who: null }; renderHeader(); }
    return { status: res.status, data };
  } catch (e) {
    return { status: 0, data: { detail: { reason: "network" } } };
  }
}
const reasonOf = (r) => (r.data && r.data.detail && (r.data.detail.reason || r.data.detail)) || `HTTP ${r.status}`;
const whyText = (w) => WHY[w] || w || "";
const can = (perm) => (S.me.perms || []).includes(perm);

// ───────────────────────── 값 ─────────────────────────
function chan(tag) { return CH[tag] || { tag, label: tag, unit: "", kind: "number" }; }
function unitText(u) { return UNIT[u] ?? u ?? ""; }
function linkOk() {
  const l = S.link;
  return !!l && (l.state === "online" || l.state === "version_mismatch") && S.hbRx > 0 && nowS() - S.hbRx < HB_STALE_S;
}
function val(tag) {
  const i = tag.indexOf(".");
  const src = tag.slice(0, i), key = tag.slice(i + 1);
  if (src === "mega") {
    const v = S.hb ? S.hb[key] : undefined;
    return { v, has: v !== undefined, age: S.hbRx ? nowS() - S.hbRx : Infinity, stale: !linkOk(), q: S.hb ? S.hb.q : 1 };
  }
  const b = S.tel[src];
  if (!b || !b.v || !(key in b.v)) return { v: undefined, has: false, age: Infinity, stale: true, q: 1 };
  const age = nowS() - (S.rx[src] || 0);
  return { v: b.v[key], has: true, age, stale: age > STALE_S || !linkOk(), q: b.q };
}
function alarmList() { return (S.alarms && S.alarms.alarms) || []; }
function alarmsOf(tag) { return alarmList().filter((a) => a.tag === tag); }
const isLive = (a) => a.active && !a.shelved && !a.suppressed;
function worst(list) {
  let p = 0;
  for (const a of list) if (isLive(a) && (p === 0 || a.priority < p)) p = a.priority;
  return p;
}
function limits(tag) {
  let lo = null, hi = null;
  for (const a of alarmsOf(tag)) {
    if (typeof a.limit !== "number") continue;
    if (a.type === "lo") lo = lo == null ? a.limit : Math.max(lo, a.limit);
    if (a.type === "hi") hi = hi == null ? a.limit : Math.min(hi, a.limit);
  }
  return { lo, hi };
}
function range(tag) {
  const c = chan(tag);
  return (Z && Z.tag_ranges && Z.tag_ranges[tag]) || (Z && Z.ranges && Z.ranges[c.unit]) || [0, 100];
}
function fmtVal(tag, v, withUnit = true) {
  const c = chan(tag);
  if (v === undefined) return "—";
  if (v === null) return "센서 오류";
  if (tag === "sh.phase") return PHASE[v] || String(v);
  if (tag === "sh.door_out" || tag === "sh.door_in") return DOOR[v] || String(v);
  if (typeof v === "boolean") {
    if (tag === "sh.occ") return v ? "● 사람 있음" : "○ 없음";
    if (tag === "sh.ready") return readyText(v);
    if (tag === "sh.blow") return v ? "● 분사 중" : "○ 꺼짐";
    return v ? "● 켜짐" : "○ 꺼짐";
  }
  if (typeof v === "number") {
    const d = DEC[c.unit] ?? 1;
    const t = v.toFixed(d);
    return withUnit && c.unit ? `${t} ${unitText(c.unit)}` : t;
  }
  return String(v);
}
function valHtml(tag, short) {
  const r = val(tag);
  const p = worst(alarmsOf(tag));
  const c = chan(tag);
  if (!r.has) return `<span class="dim">값 없음</span>`;
  let text;
  if (typeof r.v === "number") {
    text = `${esc(fmtVal(tag, r.v, false))}<small>${esc(unitText(c.unit))}</small>`;
  } else {
    text = esc(fmtVal(tag, r.v));
  }
  const mark = p ? priIcon(p, "acked", false, 18) : "";
  const q = r.stale ? `<span class="qtag">${linkOk() ? "오래됨" : "끊김"}</span>` : (r.v === null ? `<span class="qtag">오류</span>` : "");
  return `${mark}<span class="${p ? "a" + p : ""}">${text}</span>${short ? "" : q}`;
}
function barHtml(tag) {
  const r = val(tag);
  if (!r.has || typeof r.v !== "number") return "";
  const [mn, mx] = range(tag);
  const span = mx - mn || 1;
  const pos = (x) => Math.max(0, Math.min(100, ((x - mn) / span) * 100));
  const { lo, hi } = limits(tag);
  let band = "";
  if (lo != null || hi != null) {
    const a = pos(lo ?? mn), b = pos(hi ?? mx);
    band = `<div class="ok" style="left:${a}%;width:${Math.max(0, b - a)}%"></div>`;
  }
  const p = worst(alarmsOf(tag));
  return `<div class="bar${r.stale ? " stale" : ""}" title="표시 범위 ${mn}~${mx} · 정상 ${lo ?? "—"}~${hi ?? "—"}">${band}<div class="ptr${p ? " a" + p : ""}" style="left:${pos(r.v)}%"></div></div>`;
}

// 우선순위 아이콘 — 모양이 다름: 1 ◆ 마름모 · 2 ▲ 삼각형 · 3 ■ 사각형 (색만으로 구분하지 않기)
function priShape(p, state, shelved) {
  const col = shelved ? "#9a9a9a" : ({ 1: "#d40000", 2: "#f07a00", 3: "#e8c400" }[p] || "#2a62c9");
  const hollow = state === "rtn_unack";
  const fill = hollow ? "none" : col;
  const tc = hollow ? "#111" : (p === 1 ? "#fff" : "#111");
  const shape = p === 1 ? `<polygon points="11,1 21,11 11,21 1,11" fill="${fill}" stroke="${hollow ? col : "#222"}" stroke-width="${hollow ? 2.5 : 1}"/>`
    : p === 2 ? `<polygon points="11,1.5 21,20 1,20" fill="${fill}" stroke="${hollow ? col : "#222"}" stroke-width="${hollow ? 2.5 : 1}"/>`
      : `<rect x="2.5" y="2.5" width="17" height="17" fill="${fill}" stroke="${hollow ? col : "#222"}" stroke-width="${hollow ? 2.5 : 1}"/>`;
  const ty = p === 2 ? 17 : 15.5;
  return `${shape}<text x="11" y="${ty}" text-anchor="middle" font-size="11" font-weight="700" fill="${tc}">${p}</text>`;
}
function priIcon(p, state, shelved, size = 22) {
  const blink = state === "unack" && !shelved ? " blink" : "";
  const name = { 1: "높음", 2: "중간", 3: "낮음" }[p] || "";
  return `<span class="pri${blink}" style="width:${size}px;height:${size}px;flex-basis:${size}px" title="우선순위 ${p} ${name}"><svg viewBox="0 0 22 22" aria-label="우선순위 ${p} ${name}">${priShape(p, state, shelved)}</svg></span>`;
}
function stateChip(a) {
  if (a.shelved) return `<span class="st shelved">⏸ 보류${a.shelved_until ? " ~" + fmtTime(a.shelved_until) : ""}</span>`;
  const sup = a.suppressed ? ` <span class="st suppressed">억제</span>` : "";
  return `<span class="st ${a.state}">${ASTATE[a.state] || a.state}</span>${sup}`;
}
function alarmSort(a, b) {
  const rank = (x) => (x.state === "unack" ? 0 : x.state === "rtn_unack" ? 1 : x.active ? 2 : 3);
  return rank(a) - rank(b) || a.priority - b.priority || (b.since || 0) - (a.since || 0);
}

// ───────────────────────── 머리줄 · 경보 띠 · 상황 띠 ─────────────────────────
function renderHeader() {
  const mode = S.hb && linkOk() ? S.hb.mode : null;
  const mc = $("modechip");
  mc.className = "chip" + (mode === "manual" ? " manual" : mode === "estop" ? " estop" : !mode ? " warn" : "");
  mc.innerHTML = `${mode === "manual" ? "✋" : mode === "estop" ? "⛔" : "⚙️"} 모드 <b>${mode ? MODE[mode] || mode : "모름"}</b>`;
  const l = S.link;
  const ok = linkOk();
  const lc = $("linkchip");
  lc.className = "chip" + (ok ? "" : " warn");
  lc.innerHTML = `🔌 메가 <b>${ok ? (l.state === "online" ? "연결됨" : LINK[l.state]) : (l ? (LINK[l.state] || l.state) : "모름")}</b>`;
  const lv = $("livechip");
  lv.className = "chip" + (wsUp ? "" : " warn");
  lv.innerHTML = `📡 실시간 <b>${wsUp ? "켜짐" : "끊김"}</b>`;
  const cs = S.clockStatus;
  const cc = $("clockchip");
  const piNow = nowS() + S.skew;
  const clockOk = cs ? cs.ok : (S.clock ? S.clock.clock_ok : null);
  cc.className = "chip" + (clockOk === false ? " warn" : "");
  cc.innerHTML = `🕒 <b>${fmtTime(piNow)}</b>${clockOk === false ? " · 미동기" : ""}`;
  const lb = $("loginbtn");
  if (S.me.role !== "viewer") lb.textContent = `👤 ${S.me.who} · ${S.me.role === "engineer" ? "엔지니어" : "운영"}`;
  else lb.textContent = S.me.login_enabled === false ? "👀 보기 전용" : "🔑 로그인";
  $("stopbtn").hidden = !can("cmd");
}

function renderBand() {
  const band = $("band");
  const list = alarmList().filter((a) => a.state !== "normal" || a.active || a.shelved).sort(alarmSort);
  const c = (S.alarms && S.alarms.counts) || {};
  const top = list.find((a) => !a.shelved && (a.state !== "normal"));
  band.className = top ? "p" + top.priority : "";
  const counts = `<div class="counts"><span>미확인 <b>${(c.unack || 0) + (c.rtn_unack || 0)}</b></span><span>울림 <b>${c.active || 0}</b></span><span>보류 <b>${c.shelved || 0}</b></span><span>억제 <b>${c.suppressed || 0}</b></span></div>`;
  let left;
  if (!S.alarms) left = `<div class="top-alarm muted">경보 상태를 아직 못 받았어요 (collector 확인)</div>`;
  else if (!top) left = `<div class="top-alarm"><span class="muted">● 정상 — 확인할 경보 없음</span></div>`;
  else {
    const val = top.value === null || top.value === undefined || typeof top.value === "boolean" ? "" : ` · 값 ${esc(typeof top.value === "number" ? top.value.toFixed(1) : top.value)}`;
    left = `<div class="top-alarm">${priIcon(top.priority, top.state, top.shelved)}${stateChip(top)}${top.first_out ? `<span class="st" title="같은 묶음에서 처음 울린 경보">① 처음</span>` : ""}
      <span class="msg" title="${esc(top.id)}">${esc(top.msg)}</span><span class="muted nowrap">${top.since ? fmtTime(top.since) : ""}${val}</span></div>`;
  }
  const btns = [];
  if (top && can("ack") && (top.state === "unack" || top.state === "rtn_unack")) btns.push(`<button class="primary" data-ack="${esc(top.id)}">확인</button>`);
  if (can("ack") && ((c.unack || 0) + (c.rtn_unack || 0)) > 1) btns.push(`<button data-ackall="1">모두 확인</button>`);
  btns.push(`<button data-go="#alarms">경보 목록</button>`);
  band.innerHTML = `${left}${counts}<div class="acts">${btns.join("")}</div>`;
}

const MODE_WHY = { cmd: "정지 요청 (명령)", timeout: "시간 초과", link: "연결 끊김", trip: "안전 차단", reset: "리셋" };
const TRIP_WHY = { button: "비상 정지 시연 버튼을 누름", interlock: "두 문이 동시에 열리게 됨" };
function estopCause() {
  // 메가 evt mode/to_estop의 why + 같은 때 울린 높음(1) 경보 중 처음(first-out) — 없으면 "모름"
  const ev = [...S.events].reverse().find((e) => e.kind === "evt" && e.src === "mode" && e.name === "to_estop");
  const trip = [...S.events].reverse().find((e) => e.kind === "evt" && e.src === "safety" && e.name === "trip");
  const fo = alarmList().filter((a) => a.active && a.priority === 1 && a.first_out && a.id !== "mega_estop").sort((a, b) => (a.since || 0) - (b.since || 0))[0];
  const parts = [];
  if (ev) parts.push(MODE_WHY[ev.why] || ev.why || "모름");
  if (ev && ev.why === "trip" && trip && trip.why) parts.push(TRIP_WHY[trip.why] || String(trip.why));
  if (fo) parts.push(`처음 경보: ${fo.msg}`);
  return parts.join(" · ") || "모름 (화면을 연 뒤의 이벤트가 없음 · L4 진단 참고)";
}
function renderBanners() {
  const out = [];
  if (!wsUp) out.push(`<div class="banner offline">📡 실시간 연결이 끊겼어요 <span class="muted">— 2초마다 다시 읽는 중 · 서버 · 와이파이 확인</span></div>`);
  const col = S.services.collector;
  const colAge = S.svcRx.collector ? nowS() - S.svcRx.collector : Infinity;
  if (!col || col.state === "offline" || colAge > SVC_STALE_S) {
    out.push(`<div class="banner offline">📥 collector ${col ? (col.state === "offline" ? "꺼짐" : "응답 없음") : "상태 모름"} <span class="muted">— 새 값 · 경보 · 명령이 오지 않아요 (systemctl status cleanroom-collector)</span></div>`);
  } else if (!linkOk()) {
    const l = S.link || {};
    out.push(`<div class="banner offline">🔌 메가 연결 ${esc(LINK[l.state] || l.state || "모름")} <span class="muted">— ${esc(l.port || "")} ${l.error ? "· " + esc(l.error) : ""} · 값은 마지막 값이에요 (빗금) · 메가는 혼자 자동 운전을 계속해요</span></div>`);
  } else if (S.link && S.link.state === "version_mismatch") {
    out.push(`<div class="banner">⚠️ 메가 형식 버전이 달라요 (proto ${esc(S.link.proto)}) <span class="muted">— 명령을 막았어요 · 펌웨어 확인</span></div>`);
  }
  const mode = S.hb && linkOk() ? S.hb.mode : null;
  if (mode === "estop") {
    out.push(`<div class="banner estop">⛔ 비상 정지 중 <span class="muted">— 출력은 안전 상태 · 서보 힘 풀림 · 원인: ${esc(estopCause())}</span><span class="spacer"></span>${can("cmd") ? `<button class="danger" data-cmd="reset">리셋</button>` : ""}</div>`);
  } else if (mode === "manual") {
    out.push(`<div class="banner manual">✋ 수동 운전 중 <span class="muted">— 마지막 수동 명령 10분 뒤 · 연결이 끊기면 바로 자동으로 돌아가요</span><span class="spacer"></span>${can("cmd") ? `<button data-cmd="auto">자동으로</button>` : ""}</div>`);
  }
  $("banners").innerHTML = out.join("");
}

// ───────────────────────── L1 한눈에 ─────────────────────────
const PLAN = {  // 정면 배치 (구조/README.md 치수 · 1cm = 10)
  A: { x: 0, y: 0, w: 380, h: 350 }, F: { x: 0, y: 350, w: 240, h: 95 },
  B: { x: 0, y: 445, w: 240, h: 200 }, D: { x: 240, y: 445, w: 140, h: 200 }, C: { x: 0, y: 645, w: 240, h: 80 },
};
function zoneById(id) { return Z ? Z.zones.find((z) => z.id === id) : null; }
function zoneTags(z) { return [...new Set([...(z.tags || []), ...Object.values(z.summary || {}), ...(z.equip || [])])]; }
function zoneWorst(z) { const tags = new Set(zoneTags(z)); return worst(alarmList().filter((a) => tags.has(a.tag))); }
function zoneStale(z) { return zoneTags(z).some((t) => val(t).has && val(t).stale) || !linkOk(); }

function planText(x, y, text, cls = "") {
  const size = cls === "zv" ? 22 : cls === "zn" ? 18 : 19, weight = cls ? 700 : 400;
  return `<text x="${x}" y="${y}" class="${cls}" font-size="${size}" font-weight="${weight}" fill="#222">${esc(text)}</text>`;
}
function renderPlan() {
  if (!Z) return;
  const v = (t) => fmtVal(t, val(t).v);
  const g = [];
  const zoneRect = (id, r, lines) => {
    const z = zoneById(id);
    const p = z ? zoneWorst(z) : 0;
    const stale = z ? zoneStale(z) : !linkOk();
    g.push(`<g class="zone${p ? " a" + p : ""}${stale ? " stale" : ""}" data-zone="${id}"><rect class="body" x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" fill="${stale ? "url(#hatch)" : "#e9e9e9"}" stroke="${p ? { 1: "#d40000", 2: "#f07a00", 3: "#e8c400" }[p] : "#8c8c8c"}" stroke-width="${p ? 6 : 2}"/>`);
    lines.forEach((ln, i) => g.push(planText(r.x + 12, r.y + 28 + i * 31, ln[0], ln[1] || "")));
    if (p) g.push(`<svg x="${r.x + r.w - 36}" y="${r.y + 8}" width="28" height="28" viewBox="0 0 22 22">${priShape(p, "acked", false)}</svg>`);
    g.push(`</g>`);
  };
  zoneRect("A", PLAN.A, [["A 상류 챔버", "zn"], [`제습 ${v("th.pel_dehum_pct")} · 재가열 ${v("th.pel_reheat_pct")}`],
    [`가습 팬 ${v("th.hum_fan")}`], [`냉각판 ${v("th.ntc_cold_c")}`], [`방열판 ${v("th.ntc_hot_c")}`]]);
  g.push(`<g><rect x="0" y="350" width="240" height="95" fill="#dedede" stroke="#8c8c8c" stroke-width="2"/>`);
  g.push(planText(12, 378, "팬 · 분배 · HEPA", "zn"), planText(12, 406, `출력 ${v("air.fan_ch_pct")}`), planText(12, 434, `${fmtVal("air.rpm_ch1", val("air.rpm_ch1").v, false)} / ${fmtVal("air.rpm_ch2", val("air.rpm_ch2").v)}`), `</g>`);
  g.push(`<rect x="240" y="350" width="140" height="95" fill="#cfcfcf" stroke="#8c8c8c" stroke-width="2"/>`);
  zoneRect("B", PLAN.B, [["B 청정 구역", "zn"], [`${v("air.dp_pa")}`, "zv"], [`${v("th.t_main")} · ${v("th.rh_main")}`], [`PM2.5 ${v("air.pm25")}`]]);
  const ph = (PHASE[val("sh.phase").v] || "—").split(" ");
  zoneRect("D", PLAN.D, [["D 에어샤워", "zn"], [ph.slice(0, 2).join(" ")], [ph.slice(2).join(" ")], [`${v("sh.occ")}`]]);
  zoneRect("C", PLAN.C, [["C 하부 리턴", "zn"]]);
  const door = (x, tag) => {
    const st = val(tag).v;
    const dash = st === "open" ? ` stroke-dasharray="3 7" stroke-width="3"` : st === "moving" || st === "ajar" ? ` stroke-dasharray="10 5" stroke-width="7"` : ` stroke-width="7"`;
    g.push(`<line class="door ${esc(st || "")}" x1="${x}" y1="505" x2="${x}" y2="645" stroke="#222"${dash}><title>${esc(chan(tag).label)}: ${esc(fmtVal(tag, st))}</title></line>`);
  };
  door(240, "sh.door_in");
  door(380, "sh.door_out");
  $("planz").innerHTML = g.join("");
}

function zoneCard(z) {
  const p = zoneWorst(z);
  const rows = (Z.summary_keys || []).map((k) => {
    const tag = (z.summary || {})[k.key];
    if (!tag) return `<div class="row none"><span class="lbl">${esc(k.label)}</span><span class="val">센서 없음</span><span></span></div>`;
    const r = val(tag);
    return `<div class="row"><span class="lbl">${esc(k.label)}</span><span class="val${r.stale ? " stale" : ""}">${valHtml(tag, true)}</span>${barHtml(tag) || "<span></span>"}</div>`;
  }).join("");
  const eq = (z.equip || []).map((t) => {
    const ap = worst(alarmsOf(t));
    const label = chan(t).label.replace(/ (출력|회전수)$/, "");
    return `<span class="eqchip${ap ? " a" + ap : ""}" title="${esc(t)}">${esc(label)} ${esc(fmtVal(t, val(t).v))}</span>`;
  }).join("");
  const extra = z.id === "D" ? `<div class="eq"><span class="eqchip">🚪 ${esc(PHASE[val("sh.phase").v] || "—")}${val("sh.left_s").v ? ` · ${val("sh.left_s").v}초` : ""}</span></div>` : "";
  const zt = new Set(zoneTags(z));
  const any = alarmList().filter((a) => zt.has(a.tag) && isLive(a)).length;
  return `<div class="card zc${p ? " a" + p : ""}" data-zone="${z.id}"><h2>${p ? priIcon(p, "acked", false, 18) : ""}${esc(z.name)}${any ? `<span class="muted" style="font-weight:400;font-size:12.5px">· 경보 ${any}</span>` : ""}</h2>${rows}${extra}<div class="eq">${eq}</div></div>`;
}
function sysCard() {
  const mode = S.hb && linkOk() ? S.hb.mode : null;
  const c = (S.alarms && S.alarms.counts) || {};
  const svc = ["collector", "dashboard", "access", "vision"].map((n) => {
    const s = S.services[n];
    const age = S.svcRx[n] ? nowS() - S.svcRx[n] : Infinity;
    const st = !s ? "없음" : s.state === "online" && age > SVC_STALE_S ? "응답 없음" : ({ online: "켜짐", offline: "끊김", error: "오류" })[s.state] || s.state;
    return `<dt>${n}</dt><dd>${st === "켜짐" ? "● " : "○ "}${esc(st)}</dd>`;
  }).join("");
  const cs = S.clockStatus;
  return `<div class="card sysc"><h2>⚙️ 운전 · 연결</h2><dl class="kv">
    <dt>모드</dt><dd>${mode ? esc(MODE[mode]) : "모름"}</dd>
    <dt>메가</dt><dd>${esc(S.link ? LINK[S.link.state] || S.link.state : "모름")}${S.link && S.link.fw ? ` · fw ${esc(S.link.fw)}` : ""}</dd>
    <dt>에어샤워</dt><dd>${esc(PHASE[val("sh.phase").v] || "—")}</dd>
    <dt>들어가기</dt><dd>${esc(readyText(val("sh.ready").v))}</dd>
    <dt>미확인 경보</dt><dd>${(c.unack || 0) + (c.rtn_unack || 0)}${c.p1_unack ? ` (높음 ${c.p1_unack})` : ""}</dd>
    <dt>시각</dt><dd>${cs ? (cs.ok ? `맞음 (${esc(clockSrc(cs.source))})` : "미동기") : "—"}</dd>${svc}</dl></div>`;
}
function renderL1() {
  if (!Z) return;
  renderPlan();
  $("zones").innerHTML = Z.zones.map(zoneCard).join("") + sysCard();
  renderCam();
  camLoop();
}

// ───────────────────────── L1 사람 감지 (외부 카메라) ─────────────────────────
const VIS_LOST_S = 5, VIS_STALE_S = 3;      // status 1초 · persons 0.2초마다 (다시 읽기 2초 주기에도 안 깜빡이게)
const VID_STALE_S = 3, VID_DROP_S = 10;     // 그림이 멈췄다고 알리는 때 · 지우는 때
const FLOOR = { B: { x: 0, w: 24, name: "B 청정 구역" }, D: { x: 24, w: 14, name: "D 에어샤워실" }, d: 20 };  // 모형 cm · 1cm = 10
const CAM = { n: 0, at: 0, since: 0, url: null, busy: false };
function visionState() {
  const v = S.vision, now = nowS();
  const st = S.visRx.status ? now - S.visRx.status : Infinity, ps = S.visRx.persons ? now - S.visRx.persons : Infinity;
  if (!v.status && !v.lost) return { id: "none", text: "○ 카메라 없음" };
  if (v.lost || st > VIS_LOST_S) return { id: "lost", text: `✕ 비전 끊김${isFinite(st) ? ` · ${fmtAge(st)} 전` : ""}` };
  if (v.status.ok === false) return { id: "nofloor", text: "△ 바닥 위치 모름" };
  if (ps > VIS_STALE_S) return { id: "stale", text: `△ 위치 오래됨 · ${fmtAge(ps)} 전` };
  return { id: "ok", text: `● 켜짐 · 1초에 ${Number(v.status.fps || 0).toFixed(0)}번` };
}
const VIS_NOTE = {
  none: "외부 카메라에서 신호를 받은 적이 없어요. 비전 파이를 켜면 저절로 나와요.",
  lost: "사람 위치와 인원을 알 수 없어요. 비전 파이의 전원, 와이파이, 카메라 리본을 봐요. 차압과 팬은 그대로 움직여요.",
  nofloor: "바닥 마커를 못 찾아서 위치와 인원을 셀 수 없어요. 영상은 나와요.",
  stale: "마지막으로 받은 위치예요. 지금과 다를 수 있어요.",
};
function renderFloor(vs) {
  const known = vs.id === "ok" || vs.id === "stale";
  const ps = known ? ((S.vision.persons || {}).persons || []) : [];
  const k = Number((S.vision.status || {}).k) || 0;
  const cnt = { B: 0, out: 0 };                   // D는 벽에 가려 카메라에 안 보임
  for (const p of ps) if (p.zone in cnt) cnt[p.zone]++;
  const box = (id) => {
    const z = FLOOR[id], x = z.x * 10, w = z.w * 10;
    return `<rect class="fz" x="${x}" y="0" width="${w}" height="${FLOOR.d * 10}"/><text x="${x + 2}" y="-8">${z.name}</text><text class="cnt" x="${x + w - 8}" y="26">${id === "D" ? "안 보임" : known ? cnt[id] + "명" : "—"}</text>`;
  };
  const dots = k > 0 ? ps.map((p) => {
    const x = Math.min(Math.max(p.x_m * 1000 / k, -8), 248), y = Math.min(Math.max(p.y_m * 1000 / k, -8), 212);
    return `<circle class="pd${p.zone === "out" ? " out" : ""}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="12"/><text class="pi" x="${x.toFixed(1)}" y="${(y + 4.5).toFixed(1)}">${esc(p.id)}</text>`;
  }).join("") : "";
  $("floor").innerHTML = `${box("B")}${box("D")}<path class="fd" d="M240 80V130M380 80V130"/>${dots}<text x="0" y="226">▼ 카메라 쪽</text>${cnt.out ? `<text x="380" y="226" text-anchor="end">매트 밖 ${cnt.out}명</text>` : ""}`;
  $("floor").parentElement.classList.toggle("old", vs.id !== "ok");
}
function renderCam() {
  const vs = visionState(), video = can("video");
  $("camstate").textContent = vs.text;
  renderFloor(vs);
  document.querySelector(".cam2").classList.toggle("v", video);
  $("vid").hidden = !video;
  $("camnote").textContent = VIS_NOTE[vs.id] || (video ? "흰 상자 = 위치를 잡은 사람 · 점선 상자 = 매트에서 멀거나 발이 안 보여 세지 않은 사람 · 영상은 저장하지 않아요" : "위에서 본 바닥이에요. 점선은 문 자리예요.");
  if (!video) return dropFrame();
  if (!CAM.since) CAM.since = nowS();
  const age = CAM.at ? nowS() - CAM.at : Infinity;
  if (CAM.url && (vs.id === "lost" || age > VID_DROP_S)) dropFrame();
  const has = !!CAM.url;
  $("vid").classList.toggle("none", !has);
  $("vid").classList.toggle("old", has && age > VID_STALE_S);
  $("cammsg").textContent = has ? (age > VID_STALE_S ? `△ 영상 멈춤 · ${fmtAge(age)} 전 그림` : "")
    : vs.id === "none" ? "○ 카메라 없음" : vs.id === "lost" ? "✕ 비전 끊김"
    : nowS() - CAM.since > VIS_LOST_S ? "✕ 영상이 안 와요" : "영상 기다리는 중";
}
function dropFrame() {
  if (CAM.url) { URL.revokeObjectURL(CAM.url); CAM.since = nowS(); }
  CAM.url = null; CAM.at = 0;
  if (!can("video")) CAM.since = 0;
  $("camimg").hidden = true; $("camimg").removeAttribute("src"); $("cambox").innerHTML = "";
}
async function showFrame(res) {
  const blob = await res.blob(), url = URL.createObjectURL(blob), img = $("camimg");
  let boxes = [];
  try { boxes = JSON.parse(res.headers.get("X-Boxes") || "[]"); } catch (e) { /* 상자 없이 그림만 */ }
  const pre = new Image();
  pre.src = url;
  try { await pre.decode(); } catch (e) { URL.revokeObjectURL(url); return; }
  if (!can("video")) { URL.revokeObjectURL(url); return; }  // 받는 사이에 로그아웃
  const old = CAM.url;
  img.src = url; img.hidden = false;
  CAM.url = url; CAM.n = Number(res.headers.get("X-Frame")) || 0; CAM.at = nowS() - (Number(res.headers.get("X-Age")) || 0);
  $("cambox").innerHTML = boxes.map((b) => {
    const [x, y, w, h, , used] = b.map(Number), a = `x="${x}" y="${y}" width="${w}" height="${h}"`;
    return used ? `<rect class="bo" ${a}/><rect class="bi" ${a}/>` : `<rect class="bn" ${a}/>`;
  }).join("");
  if (old) setTimeout(() => URL.revokeObjectURL(old), 500);
}
async function camLoop() {  // 보고 있을 때만 한 장씩 (서버가 새 그림을 잠깐 기다려 줌)
  if (CAM.busy) return;
  CAM.busy = true;
  try {
    while (view === "l1" && !document.hidden && can("video")) {
      const ab = new AbortController(), timer = setTimeout(() => ab.abort(), 6000);
      try {
        const res = await fetch(`/api/vision/frame?after=${CAM.n}`, { credentials: "same-origin", signal: ab.signal });
        if (res.status === 200) await showFrame(res);
        else if (res.status === 401 || res.status === 403) { await loadMe(); scheduleRender(); break; }
        else if (res.status !== 204) await new Promise((r) => setTimeout(r, 1000));
      } catch (e) { await new Promise((r) => setTimeout(r, 1000)); } finally { clearTimeout(timer); }
    }
  } finally { CAM.busy = false; }
}

// ───────────────────────── L2 구역 ─────────────────────────
let L2 = { zone: "B", built: null, sparkAt: 0 };
function buildL2() {
  const z = zoneById(L2.zone) || Z.zones[0];
  L2.zone = z.id;
  $("zonetabs").innerHTML = Z.zones.map((x) => `<button data-zone2="${x.id}" class="${x.id === z.id ? "on" : ""}">${esc(x.short || x.name)}</button>`).join("");
  $("l2title").textContent = z.name;
  const assumed = new Set(Z.assumed || []);
  $("l2rows").innerHTML = (z.tags || []).map((t, i) => {
    const c = chan(t);
    const ph = c.status === "placeholder" ? `<span class="placeholder-tag" title="각 파트가 정하기 전 임시 이름">임시</span>` : "";
    const as = assumed.has(t) ? `<span class="placeholder-tag" title="구역 배치가 가정이에요 (zones.json)">배치 가정</span>` : "";
    return `<tr id="l2r${i}"><td>${esc(c.label)}${ph}${as}</td><td class="mono hide-s dim">${esc(t)}</td><td class="v" id="l2v${i}"></td><td id="l2b${i}"></td><td class="hide-s"><canvas class="spark" id="l2s${i}" width="150" height="30"></canvas></td></tr>`;
  }).join("");
  L2.built = z.id;
  L2.sparkAt = 0;
  buildL2Ctl(z);
}
function updateL2() {
  const z = zoneById(L2.zone);
  if (!z) return;
  if (L2.built !== z.id) buildL2();
  (z.tags || []).forEach((t, i) => {
    const r = val(t);
    const p = worst(alarmsOf(t));
    const row = $("l2r" + i);
    if (!row) return;
    row.className = p ? "a" + p : "";
    $("l2v" + i).className = "v" + (r.stale && r.has ? " stale" : "");
    $("l2v" + i).innerHTML = valHtml(t);
    $("l2b" + i).innerHTML = barHtml(t);
  });
  const tags = new Set(zoneTags(z));
  const al = alarmList().filter((a) => tags.has(a.tag) || (z.id === "D" && a.group === "sh")).sort(alarmSort);
  $("l2alarms").innerHTML = al.map((a) => `<tr><td>${priIcon(a.priority, a.state, a.shelved, 18)}</td><td>${esc(a.msg)}${a.assumed ? ` <span class="placeholder-tag">한계 가정</span>` : ""}</td><td>${stateChip(a)}</td><td class="num">${a.limit ?? ""}</td></tr>`).join("")
    || `<tr><td class="muted">이 구역에 정해진 경보 없음</td></tr>`;
  updateL2Ctl();
  if (Date.now() - L2.sparkAt > 10000) { L2.sparkAt = Date.now(); loadSparks(z); }
}
async function loadSparks(z) {
  const tags = (z.tags || []).filter((t) => chan(t).kind === "number").slice(0, 12);
  if (!tags.length) return;
  const r = await api("GET", `/api/trend?tags=${encodeURIComponent(tags.join(","))}&minutes=10&points=120`);
  if (r.status !== 200 || L2.zone !== z.id) return;
  (z.tags || []).forEach((t, i) => {
    const s = r.data.series[t];
    const cv = $("l2s" + i);
    if (cv && s && s.t) drawSpark(cv, s, t, r.data.from, r.data.to);
  });
}
function drawSpark(cv, s, tag, t0, t1) {
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth || 150, H = cv.clientHeight || 30;
  cv.width = W * dpr; cv.height = H * dpr;
  const ctx = cv.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);
  const ys = s.avg.filter((x) => x != null);
  if (!ys.length) { ctx.fillStyle = "#888"; ctx.font = "11px sans-serif"; ctx.fillText("기록 없음", 4, 18); return; }
  const { lo, hi } = limits(tag);
  let mn = Math.min(...s.min.filter((x) => x != null)), mx = Math.max(...s.max.filter((x) => x != null));
  if (mx - mn < 1e-6) { mn -= 1; mx += 1; }
  const X = (t) => ((t - t0) / (t1 - t0)) * W, Y = (v) => H - 3 - ((v - mn) / (mx - mn)) * (H - 6);
  ctx.strokeStyle = "#303030"; ctx.lineWidth = 1.4; ctx.beginPath();
  s.t.forEach((t, i) => { const v = s.avg[i]; if (v == null) return; i && s.avg[i - 1] != null ? ctx.lineTo(X(t), Y(v)) : ctx.moveTo(X(t), Y(v)); });
  ctx.stroke();
  for (const [lim, col] of [[lo, "#d40000"], [hi, "#f07a00"]]) {
    if (lim == null || lim < mn || lim > mx) continue;
    ctx.strokeStyle = col; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.moveTo(0, Y(lim)); ctx.lineTo(W, Y(lim)); ctx.stroke(); ctx.setLineDash([]);
  }
}

function lockNote(perm) {
  if (S.me.role === "viewer") return `<div class="lock">🔒 조작하려면 로그인 (${S.me.login_enabled === false ? "PIN이 설정되지 않아 보기만 돼요" : "운영 PIN"})</div>`;
  if (perm && !can(perm)) return `<div class="lock">🔒 엔지니어 역할만</div>`;
  return "";
}
function buildL2Ctl(z) {
  const parts = [`<h2>🎛 조작</h2><div id="ctllock"></div>`,
    `<h3>운전 모드</h3><div class="line"><button data-cmd="auto">자동</button><button data-cmd="manual">수동</button><button class="danger" data-cmd="estop">⏹ 정지 요청</button><button data-cmd="reset">리셋</button></div>
     <div class="note">정지 요청 = 메가에 estop을 보내는 화면 버튼이에요. 물리 비상 정지(멀티탭 전체 스위치)를 대신하지 않아요.</div>`];
  if (z.id === "D") {
    parts.push(`<h3>출입 (자동 모드)</h3><div class="line"><button data-cmd="enter">들어가기 순서</button><button data-cmd="exit">나가기 순서</button><button data-exitbtn="1">🚪 나가기 버튼 (카드)</button><button data-cmd="clear">비었음 확인</button></div>
      <div class="note" id="readynote"></div><div class="note" id="accessnote"></div>`);
  }
  if ((z.set || []).length) {
    parts.push(`<h3>수동 조작 (수동 모드만 · set)</h3>` + z.set.map((s) => `<div class="line"><label>${esc(s.label)}</label><button data-set="${esc(s.k)}" data-v="1">${esc(s.on)}</button><button data-set="${esc(s.k)}" data-v="0">${esc(s.off)}</button></div>`).join(""));
  }
  if ((z.sp || []).length) {
    parts.push(`<h3>목표값 (sp · 엔지니어 · 사유 필수)</h3>` + z.sp.map((s, i) => `<div class="line"><label>${esc(s.label)}</label><input type="number" id="sp${i}" min="${s.min}" max="${s.max}" step="${s.step || 1}" placeholder="${s.default}"> <span class="muted">${esc(s.unit)} (${s.min === s.max ? s.min : `${s.min}~${s.max}`})</span><button data-sp="${i}">바꾸기</button></div>`).join("")
      + `<div class="note">기본값은 가정이에요 (메가_라즈베리파이_메시지_형식.md 5장). 메가가 범위를 다시 검사해요.</div>`);
  }
  $("l2ctl").innerHTML = parts.join("");
}
function updateL2Ctl() {
  const lock = $("ctllock");
  if (!lock) return;
  lock.innerHTML = lockNote("cmd");
  const mode = S.hb && linkOk() ? S.hb.mode : null;
  const ok = can("cmd") && linkOk();
  const phase = val("sh.phase").v, ready = val("sh.ready").v;
  $("l2ctl").querySelectorAll("button[data-cmd]").forEach((b) => {
    const c = b.dataset.cmd;
    b.disabled = !ok || (c === "reset" ? mode !== "estop" : c === "estop" ? mode === "estop"
      : mode === "estop" || (c === "auto" && mode === "auto") || (c === "manual" && mode === "manual") || ((c === "enter" || c === "exit" || c === "clear") && mode !== "auto")
        || (c === "enter" && (phase !== "idle" || ready === false)) || (c === "clear" && phase !== "fault" && phase !== "drain"));
  });
  const rn = $("readynote");
  if (rn) {
    rn.textContent = phase === "fault" ? "멈춤: 안쪽 문은 닫고 바깥문은 열어 두었어요. 문과 거리 센서를 고치고 안이 빈 것을 눈으로 본 뒤 '비었음 확인'을 눌러요."
      : phase === "drain" ? "안에 사람이 있는 것으로 보여 바깥문을 열어 두었어요. 정말 비었으면 '비었음 확인'을 눌러요."
        : `${readyText(ready)} — 들어가기는 차압과 먼지가 목표에 들어온 채 30초 뒤에 열려요. 나가기는 늘 돼요.`;
  }
  $("l2ctl").querySelectorAll("button[data-set]").forEach((b) => { b.disabled = !ok || mode !== "manual"; });
  $("l2ctl").querySelectorAll("button[data-sp]").forEach((b) => { b.disabled = !can("sp") || !linkOk() || mode === "estop"; });
  const eb = $("l2ctl").querySelector("button[data-exitbtn]");
  if (eb) {
    const acc = S.services.access;
    const accOn = acc && acc.state === "online";
    eb.disabled = !can("access_exit") || !accOn || mode !== "auto";
    $("accessnote").textContent = accOn ? "나가기 버튼은 출입(access) 서비스가 안에 있는 카드로 나가기 순서를 시작해요 (카드 안/밖 기록도 바뀜)."
      : "출입(access) 서비스가 꺼져 있어요 → 나가기 버튼 대신 '나가기 순서'(메가 exit 명령)를 쓰면 카드 안/밖 기록은 바뀌지 않아요.";
  }
}

// ───────────────────────── 조작 (확인 대화 상자) ─────────────────────────
function confirmDlg({ title, html, okLabel = "확인", danger = false, reason = "optional" }) {
  return new Promise((resolve) => {
    const d = $("dlg");
    $("dlgtitle").textContent = title;
    $("dlgbody").innerHTML = html || "";
    $("dlgreasonwrap").hidden = reason === "none";
    $("dlgreq").textContent = reason === "required" ? "(필수 · 감사 기록에 남아요)" : "(선택)";
    $("dlgreason").value = "";
    $("dlgerr").hidden = true;
    $("dlgok").textContent = okLabel;
    $("dlgok").className = danger ? "danger" : "primary";
    const onOk = (e) => {
      if (reason === "required" && !$("dlgreason").value.trim()) {
        e.preventDefault(); $("dlgerr").textContent = "사유를 적어 주세요"; $("dlgerr").hidden = false; $("dlgreason").focus(); return;
      }
    };
    $("dlgok").onclick = onOk;
    d.onclose = () => {
      d.onclose = null;
      resolve(d.returnValue === "ok" ? { reason: $("dlgreason").value.trim(), dlg: d } : null);
    };
    d.returnValue = "";
    d.showModal();
    (reason === "none" ? $("dlgcancel") : $("dlgreason")).focus();
  });
}
function cmdResultText(op, r) {
  const name = OPNAME[op] || op;
  if (r.status === 202 || (r.data && r.data.state === "pending")) return `… ${name}: 메가 응답 기다리는 중 (L4 진단 · 명령 기록에서 확인)`;
  if (r.status !== 200) return `✗ ${name}: ${whyText(reasonOf(r))}`;
  const d = r.data;
  if (d.state === "done") return `✓ ${name} ${d.queued ? "기억해 둠 — 지금 순서가 끝나면 시작해요" : "완료"}${d.dup ? " (같은 명령 다시 받음)" : ""}`;
  if (d.state === "rejected") return `✗ ${name} 거절: ${whyText(d.why)}`;
  return `✗ ${name}: ${whyText(d.why || d.state)}`;
}
const CMD_SPEC = {
  auto: { op: "mode", v: "auto", title: "자동 운전으로 바꿀까요?", html: "수동 출력이 풀리고 메가 자동 제어로 돌아가요." },
  manual: { op: "mode", v: "manual", title: "수동 운전으로 바꿀까요?", html: "자동 제어가 멈추고 화면에서 출력을 직접 조작해요. 마지막 수동 명령 10분 뒤 자동으로 돌아가요. 출입 순서 중에는 거절돼요.", danger: true },
  estop: { op: "estop", title: "⏹ 정지 요청 (estop)을 보낼까요?", html: "메가가 출력을 안전 상태로 · 분사 끔 · 출입 순서 중단 · 서보 힘을 풀어요. 다시 시작은 리셋으로만 돼요.<br><b>화면 버튼은 물리 비상 정지가 아니에요</b> — 위험하면 멀티탭 전체 스위치를 끄세요.", danger: true, okLabel: "정지 요청 보내기" },
  reset: { op: "reset", title: "리셋할까요?", html: "비상 정지를 풀고 <b>바로 자동 운전</b>으로 돌아가요. 두 문을 하나씩 닫고, 청정 구역 팬(P12 Pro ×2)을 먼저 30초 돌린 뒤 온습도 제어를 켜요. 위험 원인이 남아 있으면 메가가 거절해요.", danger: true, okLabel: "리셋" },
  enter: { op: "enter", title: "들어가기 순서를 시작할까요?", html: "바깥문 열림 → 닫힘 → 분사 → 먼지 빠지기 기다림 → 안쪽 문 열림 → 닫힘. 차압 · 먼지가 준비됨일 때만 돼요. 보통은 카드를 찍어 시작해요 (화면은 예비).", danger: true },
  exit: { op: "exit", title: "나가기 순서를 시작할까요?", html: "안쪽 문 열림 → 닫힘 → 바깥문 열림 → 닫힘 (분사 없음). 다른 순서가 도는 중이면 메가가 하나 기억했다가 이어서 해요. 메가 exit 명령을 바로 보내요 — 카드 안/밖 기록은 바뀌지 않아요.", danger: true },
  clear: { op: "clear", title: "에어샤워 안이 비었나요?", html: "<b>안을 눈으로 보고</b> 비어 있을 때만 눌러요. 문을 다시 닫아 보고 대기로 돌아가요. 문이 또 안 닫히면 다시 멈춰요.", danger: true, okLabel: "비었음 확인" },
};
async function sendCmd(key) {
  const spec = CMD_SPEC[key];
  if (!spec) return;
  if (!can("cmd")) { openLogin(); return; }
  const ok = await confirmDlg({ title: spec.title, html: spec.html, danger: !!spec.danger, okLabel: spec.okLabel || "보내기" });
  if (!ok) return;
  const body = { op: spec.op, reason: ok.reason };
  if (spec.v !== undefined) body.v = spec.v;
  toast(`${OPNAME[spec.op]} 보내는 중…`, 1500);
  const r = await api("POST", "/api/commands", body);
  toast(cmdResultText(spec.op, r));
  scheduleRender();
}
async function sendSet(k, v) {
  const s = (zoneById("D").set || []).find((x) => x.k === k) || { label: k, on: "1", off: "0" };
  const ok = await confirmDlg({ title: `${s.label} ${v ? s.on : s.off}?`, html: `수동 조작 <span class="mono">set ${esc(k)} ${v}</span> · 두 문이 동시에 열리게 되면 메가가 거절해요 (interlock).`, danger: true, okLabel: v ? s.on : s.off });
  if (!ok) return;
  const r = await api("POST", "/api/commands", { op: "set", k, v, reason: ok.reason });
  toast(cmdResultText("set", r));
}
async function sendSp(i) {
  const s = zoneById(L2.zone).sp[i];
  const v = Number($("sp" + i).value);
  if ($("sp" + i).value === "" || !isFinite(v) || v < s.min || v > s.max) { toast(`${s.label}: ${s.min}~${s.max} 사이 값을 넣어 주세요`); return; }
  const ok = await confirmDlg({ title: `${s.label}을 ${v} ${s.unit}로 바꿀까요?`, html: `목표값 <span class="mono">sp ${esc(s.k)} ${v}</span> · 바꾼 이유가 감사 기록에 남아요.`, reason: "required", okLabel: "바꾸기" });
  if (!ok) return;
  const r = await api("POST", "/api/commands", { op: "sp", k: s.k, v, reason: ok.reason });
  toast(cmdResultText("sp", r));
}
async function exitButton() {
  const ok = await confirmDlg({ title: "🚪 나가기 버튼", html: "출입 서비스가 안에 있는 카드로 나가기 순서를 시작해요.", okLabel: "나가기" });
  if (!ok) return;
  const r = await api("POST", "/api/access/exit", { reason: ok.reason });
  if (r.status === 200) toast(`✓ 나가기: ${esc(r.data.result || "보냄")}`);
  else if (r.status === 202) toast("… 나가기: 출입 서비스 응답 기다리는 중");
  else toast(`✗ 나가기: ${whyText(reasonOf(r)) || (r.data && r.data.why) || r.status}`);
}
async function ack(id) {
  if (!can("ack")) { openLogin(); return; }
  if (id === "*") {
    const ok = await confirmDlg({ title: "미확인 경보를 모두 확인할까요?", html: "울리고 있는 원인은 그대로예요 — 확인은 '봤다'는 뜻이에요.", okLabel: "모두 확인" });
    if (!ok) return;
    const r = await api("POST", "/api/alarms/ack", { alarm: "*", reason: ok.reason });
    toast(r.status < 300 ? "✓ 모두 확인 보냄" : `✗ ${whyText(reasonOf(r))}`);
    return;
  }
  const r = await api("POST", "/api/alarms/ack", { alarm: id });
  toast(r.status < 300 ? `✓ 확인: ${id}` : `✗ ${whyText(reasonOf(r))}`);
}
async function shelve(id) {
  const a = alarmList().find((x) => x.id === id);
  if (!a) return;
  if (a.priority === 1) { toast(WHY.p1_no_shelve); return; }
  const ok = await confirmDlg({
    title: `보류: ${a.msg}`,
    html: `<label>보류 시간 <select id="shelvemin"><option value="5">5분</option><option value="15" selected>15분</option></select></label><div class="note">보류 중에는 이 경보가 울리지 않아요. 시간이 지나면 다시 판단해요 (경보 원칙 v0: 최대 15분 · 사유 필수).</div>`,
    reason: "required", okLabel: "보류",
  });
  if (!ok) return;
  const r = await api("POST", `/api/alarms/${encodeURIComponent(id)}/shelve`, { minutes: Number($("shelvemin").value), reason: ok.reason });
  toast(r.status < 300 ? `⏸ 보류: ${id}` : `✗ ${whyText(reasonOf(r))}`);
}
async function unshelve(id) {
  const r = await api("POST", `/api/alarms/${encodeURIComponent(id)}/unshelve`, { reason: "" });
  toast(r.status < 300 ? `▶ 보류 풀기: ${id}` : `✗ ${whyText(reasonOf(r))}`);
}

// ───────────────────────── 로그인 · 시각 ─────────────────────────
function openLogin() {
  if (S.me.role !== "viewer") {
    confirmDlg({ title: `로그아웃할까요? (${S.me.who})`, html: "", reason: "none", okLabel: "로그아웃" }).then(async (ok) => {
      if (!ok) return;
      await api("POST", "/api/logout");
      await loadMe();
      toast("로그아웃했어요");
    });
    return;
  }
  const off = S.me.login_enabled === false;
  $("loginoff").hidden = !off;
  $("loginon").hidden = off;
  $("loginok").hidden = off;
  $("loginoff").textContent = off ? `운영 로그인이 꺼져 있어요 (PIN 없음) — 화면은 보기만 돼요. ${S.me.login_hint || ""}` : "";
  $("loginerr").hidden = true;
  $("pin").value = "";
  $("logindlg").showModal();
  if (!off) $("pin").focus();
}
async function doLogin() {
  const pin = $("pin").value;
  if (!pin) return;
  const r = await api("POST", "/api/login", { pin });
  $("pin").value = "";
  if (r.status === 200) {
    $("logindlg").close();
    await loadMe();
    toast(`로그인: ${r.data.who} (${r.data.role === "engineer" ? "엔지니어" : "운영"})`);
    autoClockSync();
    return;
  }
  const why = reasonOf(r);
  $("loginerr").textContent = why === "bad_pin" ? "PIN이 틀렸어요" : why === "locked" ? `실패가 많아 잠시 막혔어요 (${r.data.detail.retry_s}초 뒤 다시)` : whyText(why);
  $("loginerr").hidden = false;
}
async function loadMe() {
  const r = await api("GET", "/api/me");
  if (r.status === 200) S.me = r.data;
  renderHeader(); scheduleRender(true);
}
async function loadClock() {
  const r = await api("GET", "/api/clock");
  if (r.status === 200) { S.clockStatus = r.data; S.skew = r.data.pi_time - nowS(); }
}
async function syncClock(auto) {
  const r = await api("POST", "/api/clock/sync", { browser_epoch_ms: Date.now() });
  if (r.status === 200) {
    const d = r.data;
    toast(d.applied ? `🕒 파이 시각을 이 기기 시각으로 맞췄어요 (차이 ${d.offset_s >= 0 ? "+" : ""}${d.offset_s}초)`
      : d.dry_run ? `🕒 시각 맞춤 dry-run (실행 안 함 · 차이 ${d.offset_s}초)` : `🕒 이미 맞아요 (차이 ${d.offset_s}초)`);
  } else if (!auto || r.status !== 409) toast(`✗ 시각 맞춤: ${whyText(reasonOf(r))}`);
  await loadClock(); renderHeader();
}
function autoClockSync() {
  // 12/16 결정: 운영 노트북이 로그인하면(운영자 · 엔지니어) 브라우저 시각으로 파이 시각을 맞춤 (NTP로 맞춰져 있으면 서버가 거절)
  const c = S.clockStatus;
  if (can("clock") && c && !c.ok && c.can_sync) syncClock(true);
}

// ───────────────────────── L3 추세 ─────────────────────────
const L3 = { span: 3600, sel: new Set(), built: false, at: 0, data: null };
const RANGES = [[600, "10분"], [3600, "1시간"], [8 * 3600, "8시간"], [86400, "24시간"], [7 * 86400, "7일"]];
function buildL3() {
  if (!L3.built) {
    (Z.trend_default || []).forEach((t) => L3.sel.add(t));
    L3.built = true;
  }
  $("picker").innerHTML = `<h2>값 고르기 <span class="muted" style="font-weight:400">(8개까지)</span></h2>` + Z.zones.map((z) =>
    `<h3>${esc(z.name)}</h3>` + (z.tags || []).map((t) => `<label><input type="checkbox" data-trend="${esc(t)}" ${L3.sel.has(t) ? "checked" : ""}>${esc(chan(t).label)}</label>`).join("")).join("");
  $("ranges").innerHTML = RANGES.map(([s, n]) => `<button data-span="${s}" class="${s === L3.span ? "on" : ""}">${n}</button>`).join("")
    + `<span class="spacer"></span><a id="csvlink" class="muted" href="#">CSV 내려받기</a>`;
}
async function loadL3() {
  const tags = [...L3.sel];
  const t1 = nowS() + S.skew, t0 = t1 - L3.span;
  const kind = L3.span <= 86400 ? "raw" : "1m";
  $("csvlink").href = `/api/export.csv?kind=${kind}&t0=${t0.toFixed(0)}&t1=${t1.toFixed(0)}${tags.length ? "&tags=" + encodeURIComponent(tags.join(",")) : ""}`;
  if (!tags.length) { $("charts").innerHTML = `<div class="card muted">왼쪽에서 값을 골라 주세요</div>`; return; }
  const W = Math.max(200, Math.min(1500, ($("charts").clientWidth || 800)));
  const r = await api("GET", `/api/trend?tags=${encodeURIComponent(tags.join(","))}&t0=${t0}&t1=${t1}&points=${Math.round(W / 2)}`);
  L3.at = Date.now();
  if (r.status !== 200) { $("charts").innerHTML = `<div class="card">추세를 못 읽었어요: ${esc(whyText(reasonOf(r)))}</div>`; return; }
  L3.data = r.data;
  const keep = new Set();
  const wrap = $("charts");
  for (const t of tags) {
    const id = "ch_" + t.replace(/\W/g, "_");
    keep.add(id);
    let el = $(id);
    const s = r.data.series[t] || {};
    const isEnum = !!s.changes || chan(t).kind !== "number";
    if (!el) {
      el = document.createElement("div");
      el.className = "chart"; el.id = id;
      el.innerHTML = `<div class="title"><b>${esc(chan(t).label)}</b><span class="mono dim">${esc(t)}</span><span class="muted info"></span></div><canvas class="${isEnum ? "enum" : ""}"></canvas><div class="readout" hidden></div>`;
      wrap.appendChild(el);
      attachReadout(el, t);
    }
    el.querySelector("canvas").className = isEnum ? "enum" : "";
    drawChart(el, t, s, r.data.from, r.data.to, r.data.bucket_s, r.data.source);
  }
  [...wrap.children].forEach((c) => { if (!keep.has(c.id)) c.remove(); });
  [...wrap.children].filter((c) => !c.id).forEach((c) => c.remove());
}
function niceTicks(mn, mx, n = 4) {
  const span = mx - mn, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n + 0.5) || mag * 10;
  const out = []; for (let v = Math.ceil(mn / step) * step; v <= mx + 1e-9; v += step) out.push(+v.toFixed(6));
  return out;
}
function drawChart(el, tag, s, t0, t1, bucket, source) {
  const cv = el.querySelector("canvas");
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth || 600, H = cv.clientHeight || 150;
  cv.width = W * dpr; cv.height = H * dpr;
  const ctx = cv.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);
  ctx.font = "11px system-ui, sans-serif";
  const L = 46, R = 8, T = 6, B = 18;
  const X = (t) => L + ((t - t0) / (t1 - t0)) * (W - L - R);
  el._chart = { s, t0, t1, X, L, R, W, tag };
  const info = el.querySelector(".info");
  // 시간 눈금
  ctx.fillStyle = "#555"; ctx.strokeStyle = "#cfcfcf"; ctx.lineWidth = 1;
  const long = t1 - t0 > 86400;
  for (let i = 0; i <= 4; i++) {
    const t = t0 + ((t1 - t0) * i) / 4, x = X(t);
    ctx.beginPath(); ctx.moveTo(x, T); ctx.lineTo(x, H - B); ctx.stroke();
    const d = new Date(t * 1000);
    const lab = long ? `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}시`
      : fmtTime(t).slice(0, t1 - t0 <= 900 ? 8 : 5);
    ctx.textAlign = i === 0 ? "left" : i === 4 ? "right" : "center";
    ctx.fillText(lab, Math.min(Math.max(x, L), W - R), H - 4);
  }
  if (s.changes) {  // 글자 값 (문 상태 등) — 바뀐 순간부터 다음까지 칸으로
    const vals = chan(tag).values || [];
    const shades = ["#e6e6e6", "#a9a9a9", "#cbcbcb", "#8f8f8f", "#d8d8d8"];
    const ch = s.changes;
    ctx.textAlign = "left";
    ch.forEach(([ts, v], i) => {
      const a = Math.max(X(ts), L), b = i + 1 < ch.length ? X(ch[i + 1][0]) : X(Math.min(t1, nowS() + S.skew));
      const k = Math.max(0, vals.indexOf(v));
      ctx.fillStyle = shades[k % shades.length]; ctx.fillRect(a, T, Math.max(1, b - a), H - B - T);
      ctx.strokeStyle = "#777"; ctx.strokeRect(a, T, Math.max(1, b - a), H - B - T);
      if (b - a > 40) { ctx.fillStyle = "#111"; ctx.fillText(fmtVal(tag, v), a + 4, T + 18); }
    });
    info.textContent = `${ch.length}번 바뀜`;
    return;
  }
  const n = (s.t || []).length;
  if (!n) { ctx.fillStyle = "#666"; ctx.textAlign = "left"; ctx.fillText("이 기간 기록 없음", L + 8, T + 20); info.textContent = ""; return; }
  const { lo, hi } = limits(tag);
  let mn = Infinity, mx = -Infinity;
  s.min.forEach((v) => { if (v != null) mn = Math.min(mn, v); });
  s.max.forEach((v) => { if (v != null) mx = Math.max(mx, v); });
  for (const lim of [lo, hi]) if (lim != null && lim > mn - (mx - mn) * 1.5 && lim < mx + (mx - mn) * 1.5) { mn = Math.min(mn, lim); mx = Math.max(mx, lim); }
  if (!isFinite(mn)) { mn = 0; mx = 1; }
  if (mx - mn < 1e-6) { mn -= 1; mx += 1; }
  const pad = (mx - mn) * 0.08; mn -= pad; mx += pad;
  const Y = (v) => T + (1 - (v - mn) / (mx - mn)) * (H - B - T);
  el._chart.Y = Y;
  ctx.textAlign = "right"; ctx.fillStyle = "#555";
  for (const v of niceTicks(mn, mx)) {
    ctx.strokeStyle = "#d6d6d6"; ctx.beginPath(); ctx.moveTo(L, Y(v)); ctx.lineTo(W - R, Y(v)); ctx.stroke();
    ctx.fillText(String(+v.toFixed(2)), L - 4, Y(v) + 4);
  }
  const gap = (i) => i > 0 && s.t[i] - s.t[i - 1] > bucket * 2.5;  // 기록이 빈 구간은 선을 끊음
  // 시각 미동기 구간 (q=0) — 아래에 회색 띠
  let unsynced = 0;
  ctx.fillStyle = "#9a9a9a";
  s.t.forEach((t, i) => { if (s.q[i] === 0) { unsynced++; ctx.fillRect(X(t), H - B - 3, Math.max(1, X(t + bucket) - X(t)), 3); } });
  // 최소~최대 띠 + 평균 선
  ctx.fillStyle = "rgba(120,120,120,0.28)";
  for (let i = 0; i < n; i++) {
    if (s.min[i] == null) continue;
    const x = X(s.t[i]), w = Math.max(1, X(s.t[i] + bucket) - x);
    ctx.fillRect(x, Y(s.max[i]), w, Math.max(1, Y(s.min[i]) - Y(s.max[i])));
  }
  ctx.strokeStyle = "#262626"; ctx.lineWidth = 1.6; ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const v = s.avg[i]; if (v == null) continue;
    const x = X(s.t[i] + bucket / 2), y = Y(v);
    if (i === 0 || gap(i) || s.avg[i - 1] == null) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.stroke();
  // 경보 한계선 (색 = 그 경보 우선순위)
  ctx.lineWidth = 1.2; ctx.textAlign = "left";
  for (const a of alarmsOf(tag)) {
    if (typeof a.limit !== "number" || (a.type !== "hi" && a.type !== "lo") || a.limit < mn || a.limit > mx) continue;
    const col = { 1: "#d40000", 2: "#f07a00", 3: "#b89a00" }[a.priority] || "#555";
    ctx.strokeStyle = col; ctx.setLineDash([6, 4]); ctx.beginPath(); ctx.moveTo(L, Y(a.limit)); ctx.lineTo(W - R, Y(a.limit)); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = col; ctx.fillText(`${a.type === "lo" ? "낮음" : "높음"} ${a.limit}${a.assumed ? " (가정)" : ""}`, L + 4, Y(a.limit) - 3);
  }
  const last = [...s.avg].reverse().find((v) => v != null);
  info.textContent = `${unitText(chan(tag).unit)} · 칸 ${bucket >= 60 ? Math.round(bucket / 60) + "분" : bucket.toFixed(0) + "초"} (${source === "1m" ? "1분 집계" : "원본"})${last != null ? ` · 마지막 ${fmtVal(tag, last)}` : ""}${unsynced ? " · 아래 회색 = 시각 미동기 기록" : ""}`;
}
function attachReadout(el, tag) {
  const cv = el.querySelector("canvas"), ro = el.querySelector(".readout");
  const show = (ev) => {
    const c = el._chart; if (!c) return;
    const rect = cv.getBoundingClientRect();
    const x = (ev.touches ? ev.touches[0].clientX : ev.clientX) - rect.left;
    const t = c.t0 + ((x - c.L) / (c.W - c.L - c.R)) * (c.t1 - c.t0);
    if (c.s.changes) {
      let cur = null; for (const [ts, v] of c.s.changes) if (ts <= t) cur = v;
      ro.textContent = `${fmtTime(t, c.t1 - c.t0 > 86400)} · ${cur == null ? "—" : fmtVal(tag, cur)}`;
    } else {
      const ts = c.s.t || []; if (!ts.length) return;
      let best = 0; for (let i = 1; i < ts.length; i++) if (Math.abs(ts[i] - t) < Math.abs(ts[best] - t)) best = i;
      const u = chan(tag).unit;
      ro.textContent = `${fmtTime(ts[best], c.t1 - c.t0 > 86400)} · 평균 ${fmtVal(tag, c.s.avg[best])} (${fmtVal(tag, c.s.min[best], false)}~${fmtVal(tag, c.s.max[best], false)} ${unitText(u)})${c.s.q[best] === 0 ? " · 시각 미동기" : ""}`;
    }
    ro.hidden = false;
  };
  cv.addEventListener("mousemove", show);
  cv.addEventListener("touchstart", show, { passive: true });
  cv.addEventListener("touchmove", show, { passive: true });
  cv.addEventListener("mouseleave", () => { ro.hidden = true; });
}

// ───────────────────────── L4 진단 ─────────────────────────
const L4 = { at: 0, sys: null, diag: null, evts: [], cmds: [], audit: [] };
async function loadL4() {
  L4.at = Date.now();
  const [sys, diag, ev, cmds, audit] = await Promise.all([
    api("GET", "/api/system"), api("GET", "/api/system/diag"), api("GET", "/api/events?kinds=evt&minutes=60&limit=60"),
    api("GET", "/api/commands?minutes=1440&limit=20"), api("GET", "/api/audit?minutes=1440&limit=20"),
  ]);
  if (sys.status === 200) L4.sys = sys.data;
  if (diag.status === 200) L4.diag = diag.data;
  if (ev.status === 200) L4.evts = ev.data.items;
  if (cmds.status === 200) L4.cmds = cmds.data.items;
  if (audit.status === 200) L4.audit = audit.data.items;
  await loadClock();
  renderL4();
}
const kv = (pairs) => `<dl class="kv">${pairs.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join("")}</dl>`;
function renderL4() {
  const l = S.link || {}, st = l.stats || {}, hb = S.hb || {}, sys = L4.sys || {}, diag = L4.diag || {}, cs = S.clockStatus || {};
  const lmaxA = alarmList().find((a) => a.id === "mega_loop_slow"), ramA = alarmList().find((a) => a.id === "mega_ram_low");
  const cards = [];
  cards.push(`<div class="card"><h2>🔌 메가 연결</h2>${kv([
    ["상태", esc(LINK[l.state] || l.state || "—")], ["포트", `<span class="mono">${esc(l.port || "—")}</span>`],
    ["펌웨어 · 형식", `${esc(l.fw || "—")} · proto ${esc(l.proto ?? "—")}${l.proto_ok === false ? " ⚠ 다름" : ""}`],
    ["메가 재시작", esc(l.reboots ?? 0)], ["마지막 줄", l.last_rx_age_s != null ? `${l.last_rx_age_s}초 전 (발행 때)` : "—"],
    ["명령 줄 대기", esc(l.queue ?? 0)], ["오류", esc(l.error || "없음")],
  ])}<h3>통계 (포트 연 뒤)</h3>${kv(Object.entries(st).map(([k, v]) => [k, esc(v)]))}</div>`);
  cards.push(`<div class="card"><h2>💓 메가 hb</h2>${kv([
    ["모드", esc(MODE[hb.mode] || hb.mode || "—")], ["받은 지", S.hbRx ? fmtAge(nowS() - S.hbRx) + " 전" : "—"],
    ["켜진 뒤 (ms)", hb.ms != null ? `${fmtAge(hb.ms / 1000)} (${hb.ms})` : "—"],
    ["loop 평균", hb.loop != null ? `${hb.loop} ms` : "—"],
    ["lmax 최대", hb.lmax != null ? `${hb.lmax} ms${lmaxA ? ` (한계 ${lmaxA.limit})` : ""}` : "—"],
    ["남은 RAM", hb.ram != null ? `${hb.ram} B${ramA ? ` (한계 ${ramA.limit} · 가정)` : ""}` : "—"],
    ["시각 품질 q", hb.q === 0 ? "0 · 시각 미동기 중 기록" : esc(hb.q ?? "—")],
  ])}<h3>hello</h3>${kv([["fw", esc((S.hello || {}).fw || "—")], ["proto", esc((S.hello || {}).proto ?? "—")], ["받은 시각", fmtTime((S.hello || {}).ts, true)]])}</div>`);
  const svcRows = Object.entries(S.services).sort().map(([n, s]) => {
    const age = S.svcRx[n] ? nowS() - S.svcRx[n] : null;
    return `<tr><td>${esc(n)}</td><td>${esc(s.state)}${s.state === "online" && age > SVC_STALE_S ? " · 응답 없음" : ""}</td><td class="num">${fmtAge(s.uptime_s)}</td><td class="num">${age != null ? fmtAge(age) : "—"}</td><td class="mono dim hide-s">${esc(s.host || "")} · ${esc(s.version || "")}</td></tr>`;
  }).join("");
  cards.push(`<div class="card"><h2>🧩 서비스</h2><table class="t"><thead><tr><th>이름</th><th>상태</th><th class="num">켜진 지</th><th class="num">마지막 알림</th><th class="hide-s">호스트 · 버전</th></tr></thead><tbody>${svcRows || `<tr><td class="muted">상태 알림 없음</td></tr>`}</tbody></table></div>`);
  const disk = sys.disk || {}, db = sys.db || {};
  cards.push(`<div class="card"><h2>🖥 파이 · 기록</h2>${kv([
    ["버전", esc(sys.version || "—")], ["Python", esc(sys.python || "—")], ["플랫폼", `<span class="mono">${esc(sys.platform || "—")}</span>`],
    ["켜진 지 (파이)", fmtAge(sys.host_uptime_s)], ["켜진 지 (서버)", fmtAge(sys.app_uptime_s)],
    ["CPU 온도", sys.cpu_temp_c != null ? `${sys.cpu_temp_c} °C` : "—"],
    ["저장 공간", disk.total_bytes ? `${fmtBytes(disk.free_bytes)} 남음 / ${fmtBytes(disk.total_bytes)} (${disk.used_pct}% 사용)` : "—"],
    ["DB", db.path ? `${esc(db.path)} · ${fmtBytes(db.bytes)} · 값 약 ${db.samples_approx} · 태그 ${db.tags}` : "아직 없음"],
    ["시각 미동기 줄", db.unsynced_rows != null ? esc(db.unsynced_rows) : "—"],
    ["버스 · 화면", diag.bus ? `발행 ${diag.bus.published} · 전달 ${diag.bus.delivered} · 핸들러 오류 ${diag.bus.handler_errors} · WS ${diag.ws.clients}명 (버림 ${diag.ws.dropped})` : "—"],
    ["안쪽 카메라", sys.camera_url ? `<a href="${esc(sys.camera_url)}" target="_blank" rel="noopener">영상 열기</a>` : "모형 (영상 없음)"],
  ])}</div>`);
  const ls = cs.last_sync;
  cards.push(`<div class="card"><h2>🕒 시각</h2>${kv([
    ["상태", cs.ok ? `맞음 (${esc(clockSrc(cs.source))})` : `<b>미동기</b> (${esc(clockSrc(cs.source))})`], ["NTP", cs.ntp_synced == null ? "모름" : cs.ntp_synced ? "맞춤" : "아님"],
    ["파이 시각", esc(cs.pi_time_iso || "—")], ["이 기기와 차이", `${S.skew >= 0 ? "+" : ""}${S.skew.toFixed(2)}초 (파이 − 이 기기)`],
    ["마지막 맞춤", ls ? `${fmtTime(ls.ts, true)} · ${ls.applied ? "적용" : ls.dry_run ? "dry-run" : "안 함"} · ${esc(ls.by)} · 차이 ${ls.offset_s}초` : "—"],
  ])}${can("clock") ? `<p><button id="syncbtn" ${cs.can_sync === false ? "disabled" : ""}>이 기기 시각으로 파이 시각 맞추기</button></p>` : `<p class="note">시각 맞춤은 운영자 · 엔지니어 로그인 뒤 (로그인하면 자동으로 해요)</p>`}${cs.dry_run_only ? `<p class="note">이 서버는 dry-run만 해요 (리눅스가 아니거나 clock.allow_apply=false)</p>` : ""}</div>`);
  const au = diag.auth || {};
  cards.push(`<div class="card"><h2>🔑 로그인 설정</h2>${kv([
    ["로그인", au.login_enabled ? "켜짐" : "<b>꺼짐 (보기만)</b>"], ["PIN 출처", esc(au.source || "없음")], ["계정 수", esc(au.accounts ?? "—")],
    ["세션 비밀", au.ephemeral_secret ? "없음 → 서버를 다시 켜면 다시 로그인" : "있음"], ["나", `${esc(S.me.who || "관람")} · ${esc(S.me.role)}`],
  ])}${(au.warnings || []).map((w) => `<p class="note">⚠ ${esc(w)}</p>`).join("")}${S.me.login_hint ? `<p class="note">${esc(S.me.login_hint)}</p>` : ""}</div>`);
  const errRow = (e) => `<tr><td class="num">${fmtTime(e.ts)}</td><td class="mono">${esc(e.src)}</td><td>${esc(e.name)}</td><td class="dim">${esc(e.text)}</td></tr>`;
  const bad = (e) => /link|comm|safety|servo|sys/.test(e.src || "") || /trip|lost|reboot|bad|error|fail|timeout|abort|closed|offline/.test(e.name || "");
  cards.push(`<div class="card" style="grid-column:1/-1"><h2>⚠️ 최근 이벤트 · 오류 (1시간 · 연결 · 안전 · 시스템)</h2><div class="scroll"><table class="t"><tbody>${L4.evts.filter(bad).map(errRow).join("") || `<tr><td class="muted">없음</td></tr>`}</tbody></table></div></div>`);
  cards.push(`<div class="card"><h2>⌨️ 최근 명령 (24시간)</h2><div class="scroll"><table class="t"><tbody>${L4.cmds.map((c) => `<tr><td class="num">${fmtTime(c.ts)}</td><td>${esc(c.op)} ${esc(c.k || "")} ${esc(c.v ?? "")}</td><td>${esc(c.state)}${c.why ? " · " + esc(whyText(c.why)) : ""}</td><td class="dim">${esc(c.who || "")}</td></tr>`).join("") || `<tr><td class="muted">없음</td></tr>`}</tbody></table></div></div>`);
  cards.push(`<div class="card"><h2>📋 감사 기록 (24시간)</h2><div class="scroll"><table class="t"><tbody>${L4.audit.map((a) => `<tr><td class="num">${fmtTime(a.ts)}</td><td>${esc(a.who)}</td><td>${esc(a.action)} ${esc(a.target || "")}</td><td class="dim">${esc(a.result || "")} ${esc(a.reason || "")}</td></tr>`).join("") || `<tr><td class="muted">없음</td></tr>`}</tbody></table></div></div>`);
  cards.push(`<div class="card"><h2>🔗 더 보기</h2><p><a href="/api/docs" target="_blank">API 문서 (/api/docs)</a> · <a href="/test" target="_blank">API 시험 화면 (/test)</a></p></div>`);
  $("l4").innerHTML = cards.join("");
}

// ───────────────────────── 경보 · 기록 ─────────────────────────
const AL = { at: 0, hist: [], tl: [] };
function renderAlarmTable() {
  const all = $("allalarms").checked;
  const list = alarmList().filter((a) => all || a.state !== "normal" || a.active || a.shelved || a.suppressed).sort(alarmSort);
  $("ackall2").disabled = !can("ack");
  $("alarmrows").innerHTML = list.map((a) => {
    const btn = [];
    if (can("ack") && (a.state === "unack" || a.state === "rtn_unack")) btn.push(`<button class="small primary" data-ack="${esc(a.id)}">확인</button>`);
    if (can("shelve")) btn.push(a.shelved ? `<button class="small" data-unshelve="${esc(a.id)}">보류 풀기</button>`
      : `<button class="small" data-shelve="${esc(a.id)}" ${a.priority === 1 ? `disabled title="${WHY.p1_no_shelve}"` : ""}>보류</button>`);
    const show = (x) => x == null ? "—" : typeof x === "number" ? (Number.isInteger(x) ? String(x) : x.toFixed(2)) : typeof x === "boolean" ? (x ? "예" : "아니오") : String(x);
    const v = show(a.value);
    return `<tr class="${isLive(a) ? "a" + a.priority : ""}"><td>${priIcon(a.priority, a.state, a.shelved)}</td><td>${esc(a.msg)}<div class="mono dim">${esc(a.id)}${a.tag ? " · " + esc(a.tag) : ""}${a.assumed ? " · 한계 가정" : ""}${a.first_out ? " · ① 처음" : ""}</div></td><td>${stateChip(a)}</td><td class="num">${esc(v)} / ${a.type === "eq" ? "= " : a.type === "lo" ? "< " : a.type === "hi" ? "> " : ""}${esc(show(a.limit))}</td><td class="hide-s">${a.since ? fmtTime(a.since, true) : "—"}</td><td class="nowrap">${btn.join(" ")}</td></tr>`;
  }).join("") || `<tr><td colspan="6" class="muted">● 정상 — 울리는 경보 없음</td></tr>`;
}
async function loadAlarmLogs() {
  AL.at = Date.now();
  const [h, t] = await Promise.all([api("GET", "/api/alarms/history?minutes=1440&limit=300"), api("GET", "/api/events?minutes=60&limit=150")]);
  if (h.status === 200) AL.hist = h.data.items;
  if (t.status === 200) AL.tl = t.data.items;
  const now = nowS() + S.skew;
  const act = AL.hist.filter((r) => r.action === "activate");
  const n10 = act.filter((r) => now - r.ts <= 600).length, n60 = act.filter((r) => now - r.ts <= 3600).length;
  $("kpi").textContent = `지난 10분 경보 ${n10}건 · 1시간 ${n60}건${n10 >= 10 ? " · ⚠ 경보 홍수 (10분에 10건 이상)" : ""}`;
  const ACT = { activate: "울림", clear: "사라짐", ack: "확인", shelve: "보류", unshelve: "보류 풀림", shelve_end: "보류 끝" };
  $("alarmhist").innerHTML = AL.hist.slice(0, 150).map((r) => `<tr><td class="num">${fmtTime(r.ts, true)}</td><td>${r.priority ? priIcon(r.priority, "acked", false, 16) : ""}</td><td>${esc(ACT[r.action] || r.action)}</td><td>${esc(r.msg || r.alarm)}</td><td class="dim">${esc(r.who || "")} ${esc(r.note || "")}</td></tr>`).join("") || `<tr><td class="muted">없음</td></tr>`;
  const K = { evt: "이벤트", cmd: "명령", alarm: "경보", access: "출입", audit: "감사" };
  $("timeline").innerHTML = AL.tl.map((e) => `<tr><td class="num">${fmtTime(e.ts)}</td><td class="nowrap">${K[e.kind] || e.kind}</td><td class="mono">${esc(e.src || "")}</td><td>${esc(e.name || "")}</td><td class="dim">${esc(e.text || "")}${e.q === 0 ? " · 시각 미동기" : ""}</td></tr>`).join("") || `<tr><td class="muted">없음</td></tr>`;
}

// ───────────────────────── 화면 전환 · 그리기 ─────────────────────────
let view = "l1";
function route() {
  const h = (location.hash || "#l1").slice(1).split("/");
  view = ["l1", "l2", "l3", "l4", "alarms"].includes(h[0]) ? h[0] : "l1";
  if (view === "l2" && h[1]) L2.zone = h[1];
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("on", v.id === "v-" + view));
  document.querySelectorAll("#tabs a").forEach((a) => a.classList.toggle("on", a.dataset.view === view));
  const onTab = document.querySelector("#tabs a.on");  // 휴대폰: 고른 탭이 화면 밖이면 보이게
  if (onTab) onTab.scrollIntoView({ block: "nearest", inline: "nearest" });
  if (!Z) return;
  if (view === "l2") { L2.built = null; }
  if (view === "l3") { buildL3(); loadL3(); }
  if (view === "l4") loadL4();
  if (view === "alarms") loadAlarmLogs();
  scheduleRender(true);
}
let renderPending = false, lastRender = 0;
function scheduleRender(now) {
  if (renderPending) return;
  renderPending = true;
  const wait = now ? 0 : Math.max(0, 300 - (Date.now() - lastRender));  // 파이 키오스크에서 가볍게 (초당 3번까지)
  setTimeout(() => requestAnimationFrame(renderAll), wait);
}
function renderAll() {
  renderPending = false; lastRender = Date.now();
  renderHeader(); renderBand(); renderBanners();
  if (!Z) return;
  if (view === "l1") renderL1();
  else if (view === "l2") updateL2();
  else if (view === "alarms") renderAlarmTable();
}

// ───────────────────────── 실시간 (WebSocket) ─────────────────────────
function applySnapshot(d) {
  const t = nowS();
  S.skew = (d.ts || t) - t;
  S.hb = d.hb; S.hbRx = d.hb ? t - Math.max(0, (d.ts || 0) - d.hb.ts) : 0;
  S.link = d.link; S.hello = d.hello; S.alarms = d.alarms; S.access = d.access; S.clock = d.clock; S.vision = d.vision || {};
  S.tel = d.tel || {};
  for (const [src, b] of Object.entries(S.tel)) S.rx[src] = t - Math.max(0, (d.ts || 0) - (b.ts || 0));
  S.services = d.services || {};
  for (const [n, s] of Object.entries(S.services)) S.svcRx[n] = t - Math.max(0, (d.ts || 0) - (s.ts || 0));
  S.visRx = {};
  for (const [n, a] of Object.entries(S.vision.age || {})) S.visRx[n] = t - a;
  if (S.vision.status || S.vision.lost) setVisionSvc();
  S.events = d.events || [];
  if (d.me) S.me = d.me;
  if (d.clock_status) S.clockStatus = d.clock_status;
}
function setVisionSvc() {  // 비전은 cr/sys/status를 안 보내요 → status와 끊김 이벤트로 만듦
  const v = S.vision;
  S.services.vision = { service: "vision", state: v.lost ? "offline" : v.status.ok === false ? "error" : "online" };
  S.svcRx.vision = S.visRx.status || nowS();
}
function pushEvent(kind, p) {
  S.events.push({ kind, ...p });
  if (S.events.length > 200) S.events.splice(0, S.events.length - 200);
}
function onMessage(msg) {
  const t = nowS(), p = msg.data || {};
  S.lastMsg = t;
  switch (msg.type) {
    case "snapshot": applySnapshot(p); break;
    case "tel": S.tel[p.src] = p; S.rx[p.src] = t; break;
    case "hb": S.hb = p; S.hbRx = t; if (p.ts) S.skew = S.skew * 0.8 + (p.ts - t) * 0.2; break;
    case "link": S.link = p; if (p.event && p.event.event === "reboot") toast("⚠ 메가 재시작 감지"); break;
    case "alarm_state": S.alarms = p; break;
    case "access_state": S.access = p; break;
    case "clock": S.clock = p; loadClock(); break;
    case "status": S.services[p.service] = p; S.svcRx[p.service] = t; break;
    case "hello": S.hello = p; S.events.push({ kind: msg.type, ...p }); break;
    case "vision_persons": S.vision.persons = p; S.visRx.persons = t; break;  // 초당 여러 번 → 이벤트 목록에 넣지 않음 (비상 정지 원인이 밀려나지 않게)
    case "vision_status":
      S.vision.status = p; S.vision.lost = null; S.visRx.status = t; setVisionSvc(); break;
    case "vision_event":
      if (p.name === "vision_lost" && p.reason !== "no_floor") { S.vision.lost = p; setVisionSvc(); }
      pushEvent(msg.type, p); break;
    case "pong": return;
    default: pushEvent(msg.type, p);
  }
  scheduleRender();
}
let ws = null, wsTimer = null, pollTimer = null, backoff = 1000;
function connect() {
  try { ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws"); } catch (e) { return retry(); }
  ws.onopen = () => { wsUp = true; backoff = 1000; stopPolling(); scheduleRender(true); };
  ws.onmessage = (ev) => { try { onMessage(JSON.parse(ev.data)); } catch (e) { console.warn(e); } };
  ws.onclose = () => { wsUp = false; ws = null; startPolling(); scheduleRender(true); retry(); };
  ws.onerror = () => { try { ws.close(); } catch (e) { /* 이미 닫힘 */ } };
}
function retry() { clearTimeout(wsTimer); wsTimer = setTimeout(connect, backoff); backoff = Math.min(backoff * 2, 8000); }
async function pollState() {
  const r = await api("GET", "/api/state");
  if (r.status === 200) { applySnapshot(r.data); scheduleRender(); }
}
function startPolling() { if (!pollTimer) pollTimer = setInterval(pollState, 2000); }
function stopPolling() { clearInterval(pollTimer); pollTimer = null; }
setInterval(() => {  // 살아 있는지 확인 · 조용하면 다시 연결 (hb가 1초마다 오니 10초 조용 = 이상)
  if (ws && ws.readyState === 1) {
    ws.send("ping");
    if (S.lastMsg && nowS() - S.lastMsg > 10) { try { ws.close(); } catch (e) { /* */ } }
  }
}, 5000);

// ───────────────────────── 이벤트 연결 · 시작 ─────────────────────────
document.addEventListener("click", (e) => {
  const el = e.target.closest("button, [data-zone], [data-go]");
  if (!el) return;
  const d = el.dataset;
  if (d.go) { location.hash = d.go; return; }
  if (d.ack) return ack(d.ack);
  if (d.ackall) return ack("*");
  if (d.shelve) return shelve(d.shelve);
  if (d.unshelve) return unshelve(d.unshelve);
  if (d.cmd) return sendCmd(d.cmd);
  if (d.set) return sendSet(d.set, Number(d.v));
  if (d.sp !== undefined) return sendSp(Number(d.sp));
  if (d.exitbtn) return exitButton();
  if (d.zone2) { location.hash = "#l2/" + d.zone2; return; }
  if (d.span) { L3.span = Number(d.span); buildL3(); loadL3(); return; }
  if (el.id === "syncbtn") return syncClock(false);
  if (d.zone && el.tagName !== "BUTTON") { location.hash = "#l2/" + d.zone; }
});
document.addEventListener("change", (e) => {
  const t = e.target.dataset && e.target.dataset.trend;
  if (!t) return;
  if (e.target.checked) {
    if (L3.sel.size >= 8) { e.target.checked = false; toast("추세는 8개까지 같이 봐요"); return; }
    L3.sel.add(t);
  } else L3.sel.delete(t);
  loadL3();
});
$("allalarms").addEventListener("change", renderAlarmTable);
$("dlgreason").addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });  // Enter로 실수로 보내지 않게
$("ackall2").addEventListener("click", () => ack("*"));
$("stopbtn").addEventListener("click", () => sendCmd("estop"));
$("loginbtn").addEventListener("click", openLogin);
$("clockchip").addEventListener("click", () => { location.hash = "#l4"; });
$("loginform").addEventListener("submit", (e) => { if (e.submitter && e.submitter.id === "loginok") { e.preventDefault(); doLogin(); } });
$("pin").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doLogin(); } });
$("pinpad").innerHTML = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "C"].map((k) => `<button type="button" data-k="${k}">${k}</button>`).join("");
$("pinpad").addEventListener("click", (e) => {
  const k = e.target.dataset && e.target.dataset.k; if (!k) return;
  e.stopPropagation();
  const p = $("pin");
  p.value = k === "⌫" ? p.value.slice(0, -1) : k === "C" ? "" : (p.value + k).slice(0, 32);
});
window.addEventListener("hashchange", route);
window.addEventListener("resize", () => { if (view === "l3") loadL3(); });
setInterval(() => {  // 보이는 화면만 주기적으로 다시 읽기
  if (!Z || document.hidden) return;
  if (view === "l3" && L3.span <= 8 * 3600 && Date.now() - L3.at > (L3.span <= 3600 ? 10000 : 60000)) loadL3();
  if (view === "l4" && Date.now() - L4.at > 5000) loadL4();
  if (view === "alarms" && Date.now() - AL.at > 10000) loadAlarmLogs();
  scheduleRender();  // 나이(오래됨) · 시계 갱신
}, 1000);

async function boot() {
  const [z, ch] = await Promise.all([api("GET", "/static/zones.json"), api("GET", "/api/channels")]);
  if (z.status === 200) Z = z.data; else toast("zones.json을 못 읽었어요");
  if (ch.status === 200) for (const c of ch.data.channels) CH[c.tag] = c;
  await pollState();
  await loadClock();
  route();
  connect();
}
boot();
