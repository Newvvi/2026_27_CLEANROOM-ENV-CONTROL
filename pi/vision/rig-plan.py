#!/usr/bin/env python3
"""전시 키트 계산 — HQ 카메라(IMX477) 렌즈 · 바닥 매트 크기별 스탠드 거리 · 기울기 · 필요한 바닥.

목적: 전시장 크기를 모르는 동안 표를 미리 만들어 두고, 현장에서는 표에서 고르기만 하려고
모델: 핀홀 (렌즈 왜곡 무시) · 카메라는 매트 가운데 줄 뒤에 서서 매트를 정면으로 내려다봄
조건: 키 tall(m)인 사람이 매트 앞 끝(발) ~ 뒤 끝(머리)까지 화면 세로 안에 들어옴
      여유 margin(도)은 세로 · 가로 각각의 합계 (가장자리마다 절반) · 매트 옆 끝에 선 사람의 몸 폭은 넣지 않음
결과는 계산값(추정)이에요 · 필요한 바닥은 0.1 m 단위로 올림 · 실제 값은 V0 시험에서 확인 → parts/integration/vision.md
담당: 박지원 (integration) · 2026-12-16 · 표준 라이브러리만 사용
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

# IMX477 유효 영역 (mm) = 4056 × 3040 px × 1.55 µm
SENSOR_W_MM: float = 6.287
SENSOR_H_MM: float = 4.712
# 모형 평면 (B 청정 구역 24 + D 에어샤워실 14) × 깊이 20 cm (설계 v3.7 · v3.5는 40 × 26)
PLAN_W_M: float = 0.38
PLAN_D_M: float = 0.20


@dataclass(frozen=True)
class RigPlan:
    lens_mm: float
    mat_w_m: float
    mat_d_m: float
    stand_back_m: float  # 스탠드 ~ 매트 앞 끝 (바닥 거리)
    tilt_deg: float      # 아래로 기울이는 각
    floor_d_m: float     # 필요한 바닥 깊이 (스탠드 뒤 여유 0.3 m 포함 · 0.1 m 단위 올림) · 폭은 매트 폭
    person_near: float   # 매트 앞 끝에 선 사람이 화면 세로에서 차지하는 비율
    person_far: float    # 매트 뒤 끝


def fov_deg(lens_mm: float) -> tuple[float, float]:
    """가로 · 세로 화각 (도)."""
    h = 2 * math.degrees(math.atan(SENSOR_W_MM / 2 / lens_mm))
    v = 2 * math.degrees(math.atan(SENSOR_H_MM / 2 / lens_mm))
    return h, v


def plan(lens_mm: float, mat_w: float, mat_d: float, cam_h: float = 2.3,
         tall: float = 1.85, margin: float = 3.0, person_h: float = 1.7) -> RigPlan | None:
    """조건을 만족하는 가장 가까운 스탠드 거리를 5 cm 간격으로 찾아요 · 없으면 None."""
    hfov, vfov = fov_deg(lens_mm)

    def down(h: float, d: float) -> float:  # 높이 차 h, 거리 d인 점을 내려다보는 각 (도)
        return math.degrees(math.atan2(h, d))

    def frac(d: float) -> float:  # 거리 d에 선 사람(person_h)이 화면 세로에서 차지하는 비율
        return (down(cam_h, d) - down(cam_h - person_h, d)) / vfov

    for i in range(4, 400):
        d0 = i / 20  # 0.20 ~ 19.95 m
        near_feet = down(cam_h, d0)
        far_head = down(cam_h - tall, d0 + mat_d)
        if near_feet - far_head > vfov - margin:
            continue
        side = math.degrees(math.atan((mat_w / 2) / math.hypot(d0, cam_h)))
        if side > hfov / 2 - margin / 2:
            continue
        floor_d = math.ceil((d0 + mat_d + 0.3) * 10 - 1e-9) / 10  # 모자라게 적지 않도록 올림
        return RigPlan(lens_mm, mat_w, mat_d, d0, (near_feet + far_head) / 2,
                       floor_d, frac(d0), frac(d0 + mat_d))
    return None


def fmt_m(x: float) -> str:
    """2.0 · 1.3 · 2.08처럼 필요한 자리까지만."""
    s = f"{x:.2f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def main() -> None:
    ap = argparse.ArgumentParser(description="HQ 카메라 전시 키트 계산 (핀홀 모델 · 계산값)")
    ap.add_argument("--lens", type=float, nargs="+", default=[6.0, 4.0], help="렌즈 초점 거리 mm (보유 6 · 선택 4)")
    ap.add_argument("--scale", type=float, nargs="+", default=[5.0, 8.0], help="매트 배율 k (모형 평면 38×20 cm × k)")
    ap.add_argument("--height", type=float, default=2.3, help="카메라 높이 m")
    ap.add_argument("--tall", type=float, default=1.85, help="전신이 화면에 들어와야 하는 키 m")
    ap.add_argument("--person", type=float, default=1.7, help="화면 속 크기를 잴 사람 키 m")
    args = ap.parse_args()
    if min(args.lens + args.scale) <= 0 or args.tall <= 0 or args.person <= 0:
        ap.error("--lens · --scale · --tall · --person은 0보다 커야 해요")
    if args.height <= max(args.tall, args.person):
        ap.error("--height(카메라 높이)는 --tall · --person보다 높아야 해요")

    print("화각 (계산값): " + " · ".join(
        f"{f:g} mm {fov_deg(f)[0]:.1f}° × {fov_deg(f)[1]:.1f}°" for f in args.lens))
    print(f"조건: 카메라 높이 {args.height:g} m · 키 {args.tall:g} m 전신 · 사람 크기는 키 {args.person:g} m 기준\n")
    print("| 렌즈 | 매트 | 스탠드 거리 (매트 앞 끝까지) | 기울기 | 필요한 바닥 | 사람 크기 (화면 세로 · 뒤~앞) |")
    print("|---|---|---|---|---|---|")
    for k in args.scale:
        w, d = PLAN_W_M * k, PLAN_D_M * k
        for f in args.lens:
            p = plan(f, w, d, cam_h=args.height, tall=args.tall, person_h=args.person)
            mat = f"{k:g}배 {fmt_m(w)} × {fmt_m(d)} m"
            if p is None:
                print(f"| {f:g} mm | {mat} | 맞는 거리 없음 | | | |")
                continue
            print(f"| {f:g} mm | {mat} | {p.stand_back_m:.2f} m | {p.tilt_deg:.1f}° | "
                  f"{w:.1f} × {p.floor_d_m:.1f} m | {p.person_far * 100:.0f}~{p.person_near * 100:.0f}% |")


if __name__ == "__main__":
    main()
