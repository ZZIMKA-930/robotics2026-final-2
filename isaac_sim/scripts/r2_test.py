# r2_test.py  (Isaac Sim Script Editor)  R2 주행 시험 도우미
#
# 사용법 (매 시험마다)
#   1) Isaac Stop  ->  아래 CASE 를 고르고 ACTION = "place"  -> Run   (더키봇을 출발 조건으로 배치)
#   2) Play  ->  창 4 에서 launch 다시 실행
#   3) 더키봇이 멈추면 ACTION = "measure" -> Run   (정지 위치·오차·방향 출력)
#   4) 다 끝나면 ACTION = "reset" -> Run (Stop 상태에서)  : 원래 출발 위치로 복구

ACTION = "place"     # "place" / "measure" / "reset"
CASE = "A"           # 아래 표에서 고르기

CASES = {
    # 이름: (x, y, 방향(deg), 설명)
    "A": (0.10,  0.00,   0.0, "기준 출발 (라인 위, 정방향)"),
    "B": (0.10,  0.03,   0.0, "라인에서 왼쪽으로 3cm 벗어나 출발"),
    "C": (0.10, -0.03,  15.0, "라인에서 오른쪽 3cm + 15도 틀어진 방향"),
    "D": (0.40,  0.00, -20.0, "직선 중간에서 -20도 틀어진 방향"),
    "L": (0.50,  0.30,  90.0, "라인 이탈: 라인에서 30cm 떨어져 라인 반대쪽을 봄"),
}
DOCK_REF = (1.50, 1.10)
START_STD = (0.10, 0.00, 0.0)

import math
import omni.usd
from pxr import UsdGeom, Gf

stage = omni.usd.get_context().get_stage()
duck = stage.GetPrimAtPath("/World/Duckiebot")

def set_pose(t, yaw):
    x = UsdGeom.Xformable(duck); x.ClearXformOpOrder()
    x.AddTranslateOp().Set(Gf.Vec3d(t[0], t[1], 0.0)); x.AddRotateXYZOp().Set(Gf.Vec3f(0, 0, yaw))

if ACTION == "place":
    x, y, yaw, desc = CASES[CASE]
    set_pose((x, y), yaw)
    print(f"[R2] 시험 {CASE} 배치: ({x:.2f}, {y:.2f}), {yaw:+.0f}도  - {desc}")
    print("[R2] 이제 Play -> 창 4 launch 실행")

elif ACTION == "measure":
    from omni.physx import get_physx_interface
    r = get_physx_interface().get_rigidbody_transformation("/World/Duckiebot/chassis")
    p, q = r["position"], r["rotation"]          # q = (x, y, z, w)
    yaw = math.degrees(math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2)))
    ex, ey = (p[0] - DOCK_REF[0]) * 100, (p[1] - DOCK_REF[1]) * 100
    print(f"[R2] 시험 {CASE} 정지 위치 ({p[0]:.3f}, {p[1]:.3f}), 방향 {yaw:+.1f}도")
    print(f"[R2]   기준 (1.50, 1.10) 대비: 진행방향 {ey:+.1f} cm, 좌우 {ex:+.1f} cm, 방향 {yaw-90:+.1f}도")
    ok = abs(ey) <= 3.0 and abs(ex) <= 2.0
    print(f"[R2]   도킹 허용 범위(진행 ±3cm, 좌우 ±2cm): {'안' if ok else '밖'}")

elif ACTION == "reset":
    set_pose(START_STD[:2], START_STD[2])
    print("[R2] 더키봇을 기준 출발 위치로 복구. 이 상태로 저장(Ctrl+S)해도 됨.")
