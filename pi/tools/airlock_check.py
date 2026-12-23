#!/usr/bin/env python3
"""에어샤워 이중 문 순서 검사 — v0.2와 v0.3을 가능한 모든 경우로 돌려 꼬이는 곳을 찾아요.

목적: 문이 꼬이는지(동시에 열림 · 사람이 갇힘 · 빈 방에 분사 · 사람이 있는데 "완료")를 부품 없이 미리 확인
      → parts/integration/air-shower.md 3장 · docs/decisions 46 (💡)
방법: 사람 1 ~ 2명 · 문 2개 · 순서 단계를 묶은 상태를 하나씩 끝까지 따라감 (너비 우선 · 모든 상태)
      · 사람은 문이 닫히지 않은 동안(닫히는 중 포함) 아무 때나 지나감 · 시간 초과는 언제든 날 수 있음
      · 초음파가 고장(null) 날 수 있음 · 켜질 때 사람이 안에 있을 수 있음
한계: 시간 · 서보 · 초음파 잡음이 없는 추상 모델이에요. 펌웨어(sh.cpp)를 돌린 것이 아니고 실물 시험을 대신하지 않아요.
실행: python3 pi/tools/airlock_check.py        (저장소 루트에서 · 표준 라이브러리만)
담당: 박지원 (integration) · 2026-12-22
"""
from __future__ import annotations

from collections import deque
from typing import NamedTuple


class S(NamedTuple):
    ph: str                 # 순서 단계
    to: bool                # 시간 초과로 닫는 중인지
    out: str                # 바깥문: c 닫힘 · o 열림 · k 닫히는 중
    inn: str                # 안쪽 문
    who: tuple[str, ...]    # 사람마다 자리: O 밖 · D 에어샤워실 · B 청정 구역
    card: tuple[str, ...]   # 사람마다 카드: out · in
    act: int                # 지금 순서를 시작한 사람 (-1 없음)
    req: int                # 기억해 둔 나가기 요청 (-1 없음 · v0.3)
    ok: bool                # 초음파 정상
    clean: bool             # 고장 · 재시작을 겪지 않음 (카드 기록까지 맞아야 하는 경우)


Edge = tuple[str, S]


def occ(s: S) -> bool:
    return "D" in s.who


def set_card(s: S, v: str) -> tuple[str, ...]:
    return tuple(v if i == s.act else c for i, c in enumerate(s.card))


def people(s: S) -> list[Edge]:
    out: list[Edge] = []
    for i, p in enumerate(s.who):
        to = []
        if s.out != "c":
            to += [("O", "D")] if p == "O" else [("D", "O")] if p == "D" else []
        if s.inn != "c":
            to += [("B", "D")] if p == "B" else [("D", "B")] if p == "D" else []
        for _, q in to:
            out.append((f"사람{i + 1} {p}→{q}", s._replace(who=s.who[:i] + (q,) + s.who[i + 1:])))
    return out


def requests(s: S, v3: bool) -> list[Edge]:
    """카드 태그: 카드가 밖이고 밖에 있으면 enter · 카드가 안이고 청정 구역에 있으면 exit."""
    out: list[Edge] = []
    for i, p in enumerate(s.who):
        if p == "B" and s.card[i] == "in":
            if s.ph == "idle":
                if not v3 or (s.ok and s.req < 0):
                    out.append((f"사람{i + 1} exit", s._replace(ph="out_open2", inn="o", act=i, to=False)))
            elif v3 and s.req < 0 and s.act != i and s.ph != "fault":
                out.append((f"사람{i + 1} exit 예약", s._replace(req=i)))
        if p == "O" and s.card[i] == "out" and s.ph == "idle" and (not v3 or (s.ok and s.req < 0)):
            out.append((f"사람{i + 1} enter", s._replace(ph="in_open1", out="o", act=i, to=False)))
    return out


def ctrl_v2(s: S) -> list[Edge]:
    """지금 문서 · sh.cpp의 순서 v0.2."""
    r = s._replace
    d = occ(s) or not s.ok
    ph = s.ph
    if ph == "in_open1":
        return ([("감지", r(ph="in_close1", out="k"))] if d else []) + [("시간 초과", r(ph="in_close1", out="k", to=True))]
    if ph == "in_close1":
        return [("닫힘", r(ph="idle", out="c", act=-1, to=False) if s.to else r(ph="in_blow", out="c"))]
    if ph == "in_blow":
        return [("분사 끝", r(ph="in_open2", inn="o"))]
    if ph == "in_open2":
        return ([("나감", r(ph="in_close2", inn="k"))] if not d else []) + [("시간 초과", r(ph="in_close2", inn="k", to=True))]
    if ph == "in_close2":
        return [("닫힘", r(ph="idle", inn="c", act=-1, to=False, card=s.card if s.to else set_card(s, "in")))]
    if ph == "out_open2":
        return ([("감지", r(ph="out_close2", inn="k"))] if d else []) + [("시간 초과", r(ph="out_close2", inn="k", to=True))]
    if ph == "out_close2":
        return [("닫힘", r(ph="idle", inn="c", act=-1, to=False) if s.to else r(ph="out_open1", inn="c", out="o"))]
    if ph == "out_open1":
        return ([("나감", r(ph="out_close1", out="k"))] if not d else []) + [("시간 초과", r(ph="out_close1", out="k", to=True))]
    if ph == "out_close1":
        return [("닫힘", r(ph="idle", out="c", act=-1, to=False, card=s.card if s.to else set_card(s, "out")))]
    if ph == "boot":
        return [("문 닫음", r(ph="idle"))]
    return []


def ctrl_v3(s: S) -> list[Edge]:
    """제안 v0.3: 문이 닫힌 뒤마다 다시 확인 · 대기는 빈 방일 때만 · 모르면 바깥문을 열어 둠."""
    r = s._replace
    d, ph = occ(s), s.ph
    if not s.ok and ph not in ("fault", "fault_in", "idle", "boot"):
        # 고장: 안쪽 문을 먼저 닫고 → 바깥문을 열어 둠
        if s.inn == "o":
            return [("고장: 안쪽 문 닫기 시작", r(ph="fault_in", inn="k"))]
        if s.inn == "k":
            return [("고장: 안쪽 문 닫힘", r(ph="fault", inn="c", out="o"))]
        return [("고장: 바깥문 열어 둠", r(ph="fault", out="o"))]
    if ph == "fault_in":
        return [("안쪽 문 닫힘", r(ph="fault", inn="c", out="o"))]
    if ph == "fault":       # 운영자가 빈 방을 눈으로 보고 "비었음"을 눌러야 끝남
        return [("운영자 비었음 확인", r(ph="fault_close", out="k", ok=True))] if not d else []
    if ph in ("boot", "fault_close"):
        if not s.ok:
            return [("고장", r(ph="fault", out="o", inn="c"))]
        return [("닫힘", r(ph="drain", out="o", inn="c") if d else r(ph="idle", out="c", inn="c", act=-1, to=False))]
    if ph == "idle":
        if not s.ok:
            return [("고장", r(ph="fault", out="o"))]
        if s.req >= 0:
            i = s.req
            ok = s.card[i] == "in"
            return [("예약한 exit", r(ph="out_open2", inn="o", act=i, req=-1, to=False) if ok else r(req=-1))]
        return []
    if ph == "in_open1":
        return ([("감지", r(ph="in_close1", out="k"))] if d else []) + [("시간 초과", r(ph="in_close1", out="k", to=True))]
    if ph == "in_close1":
        if d:
            return [("닫힘 · 있음", r(ph="in_blow", out="c", to=False))]
        return [("닫힘 · 비었음", r(ph="idle", out="c", act=-1, to=False) if s.to else r(ph="in_open1", out="o"))]
    if ph == "in_blow":     # 분사 + 퍼지 + 문 사이 지연
        return [("분사 끝", r(ph="in_open2", inn="o"))]
    if ph == "in_open2":
        return ([("나감", r(ph="in_close2", inn="k"))] if not d else []) + ([("시간 초과", r(ph="in_close2", inn="k", to=True))] if d else [])
    if ph == "in_close2":
        if d:
            return [("닫힘 · 아직 있음", r(ph="drain", inn="c", out="o") if s.to else r(ph="in_open2", inn="o"))]
        return [("닫힘 · 비었음", r(ph="idle", inn="c", act=-1, to=False, card=set_card(s, "in")))]
    if ph == "out_open2":
        return ([("감지", r(ph="out_close2", inn="k"))] if d else []) + [("시간 초과", r(ph="out_close2", inn="k", to=True))]
    if ph == "out_close2":
        if d:
            return [("닫힘 · 있음", r(ph="out_open1", inn="c", out="o", to=False))]
        return [("닫힘 · 비었음", r(ph="idle", inn="c", act=-1, to=False) if s.to else r(ph="out_open2", inn="o"))]
    if ph == "out_open1":   # 시간 초과여도 닫지 않음 (빨강 깜빡임)
        return [("나감", r(ph="out_close1", out="k"))] if not d else []
    if ph == "out_close1":
        if d:
            return [("닫힘 · 아직 있음", r(ph="out_open1", out="o"))]
        return [("닫힘 · 비었음", r(ph="idle", out="c", act=-1, to=False, card=set_card(s, "out")))]
    if ph == "drain":       # 내보내기: 바깥문만 열고 빌 때까지 · 카드는 그대로
        return [("나감", r(ph="drain_close", out="k"))] if not d else []
    if ph == "drain_close":
        return [("닫힘", r(ph="drain", out="o") if d else r(ph="idle", out="c", act=-1, to=False))]
    raise AssertionError(ph)


def check(name: str, n: int, faults: bool) -> dict[str, list[str]]:
    v3 = name == "v0.3"
    ctrl = ctrl_v3 if v3 else ctrl_v2
    start = [S("idle", False, "c", "c", ("O",) * n, ("out",) * n, -1, -1, True, True)]
    if faults:              # 켜질 때 사람이 안에 있을 수 있음
        start.append(S("boot", False, "c", "c", ("D",) + ("O",) * (n - 1), ("out",) * n, -1, -1, True, False))
    par: dict[S, tuple[S | None, str]] = {s: (None, "시작") for s in start}
    q = deque(start)
    bad: dict[str, S] = {}

    def flag(k: str, s: S) -> None:
        bad.setdefault(k, s)

    while q:
        s = q.popleft()
        if s.out != "c" and s.inn != "c":
            flag("두 문이 같이 열림", s)
        cs = ctrl(s)
        if s.ph == "idle" and occ(s) and not cs:
            flag("대기인데 사람이 안에 남음", s)
        for ev, t in cs:
            if t.ph == "in_blow" and s.ph != "in_blow" and not occ(t):
                flag("빈 방에 분사", t)
            if t.card != s.card and occ(t):
                flag("사람이 있는데 완료로 기록", t)
        if n == 1 and s.ph == "idle" and s.clean and s.ok and s.who[0] in "OB" and (s.card[0] == "in") != (s.who[0] == "B"):
            flag("카드 기록과 실제 자리가 다름", s)
        nxt = people(s) + requests(s, v3) + cs
        if faults and s.ok:
            nxt.append(("초음파 고장", s._replace(ok=False, clean=False)))
        for ev, t in nxt:
            if t not in par:
                par[t] = (s, ev)
                q.append(t)
    # 갇힘: 사람이 더 움직이지 않아도, 메가가 하는 일만으로 결국 문이 하나 열리는가
    for s in par:
        if not occ(s) or s.out == "o" or s.inn == "o":
            continue
        seen, stack = {s}, [s]
        while stack:
            u = stack.pop()
            if u.out == "o" or u.inn == "o":
                continue
            cs = ctrl(u)
            if not cs:
                flag("나갈 길이 없음 (갇힘)", s)
                break
            for _, t in cs:
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
    res = {}
    for k, s in bad.items():
        path = []
        cur: S | None = s
        while cur is not None:
            p, ev = par[cur]
            path.append(ev)
            cur = p
        res[k] = path[::-1]
    print(f"\n## {name} · 사람 {n}명 · {'초음파 고장 · 재시작 포함' if faults else '고장 없음'} → 상태 {len(par)}개")
    if not res:
        print("- 문제 없음")
    for k, path in res.items():
        print(f"- ⛔ {k}: " + " → ".join(path))
    return res


def main() -> None:
    total = 0
    for name in ("v0.2", "v0.3"):
        for n in (1, 2):
            for faults in (False, True):
                r = check(name, n, faults)
                if name == "v0.3":
                    total += len(r)
    print(f"\nv0.3에서 찾은 문제: {total}개")
    raise SystemExit(1 if total else 0)


if __name__ == "__main__":
    main()
