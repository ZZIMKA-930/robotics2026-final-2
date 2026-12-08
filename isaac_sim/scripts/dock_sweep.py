# dock_sweep.py  (Isaac Sim Script Editor 에서 실행. 팀원 launch(창 4)는 꺼 둘 것)
#
# 도킹 허용 범위 자동 측정:
#   더키봇을 기준 도킹 위치(1.50, 1.10)에서 앞뒤(y)·좌우(x)로 옮겨 놓고
#   검증된 경로점 시퀀스(run_all 과 동일)로 적재해서, 큐브가 적재함 안에 남는지 판정.
#   한 번 Run 하면 9가지 위치를 차례로 시험하고 마지막에 결과 표를 출력한다. (약 5~6분)
#   측정 중에는 Isaac 화면을 건드리지 말 것.

import asyncio, math
import omni.kit.app, omni.timeline, omni.usd
from pxr import UsdGeom, UsdPhysics, Gf

BASE = (1.50, 1.10)
CASES = [  # (이름, dx, dy)  dy = 진행 방향(앞뒤), dx = 좌우
    ("기준",        0.00,  0.00),
    ("앞 +3cm",     0.00,  0.03),
    ("앞 +6cm",     0.00,  0.06),
    ("뒤 -3cm",     0.00, -0.03),
    ("뒤 -6cm",     0.00, -0.06),
    ("좌우 +2cm",   0.02,  0.00),
    ("좌우 +4cm",   0.04,  0.00),
    ("좌우 -2cm",  -0.02,  0.00),
    ("좌우 -4cm",  -0.04,  0.00),
]
START_POS = (0.1, 0.0, 0.0)

W = {
    "q0_ready":    [-1.096, -1.482,  0.083, 1.600, 0.0, 1.0],
    "q1_approach": [-1.763, -0.024, -0.040, 1.499, 0.0, 1.0],
    "q2_down":     [-1.763,  0.240,  0.139, 1.192, 0.0, 1.0],
    "q2_grasp":    [-1.763,  0.240,  0.139, 1.192, 0.0, 0.0],
    "q3_lift":     [-1.763, -0.338, -0.245, 1.618, 0.0, 0.0],
    "q4_move":     [ 0.000, -0.358, -0.228, 1.621, 0.0, 0.0],
    "q5_release":  [ 0.000, -0.187, -0.060, 1.549, 0.0, 1.0],
    "q4_open":     [ 0.000, -0.358, -0.228, 1.621, 0.0, 1.0],
}
SEQ = [("q0_ready","q0_ready",2.0,0.0),("q0_ready","q1_approach",2.0,0.5),("q1_approach","q2_down",1.5,0.5),
       ("q2_down","q2_grasp",1.0,1.0),("q2_grasp","q3_lift",2.0,0.5),("q3_lift","q4_move",2.5,0.5),
       ("q4_move","q5_release",1.5,1.0),("q5_release","q4_open",1.0,0.0),("q4_open","q0_ready",2.0,1.0)]
JOINTS = ["shoulder_pan","shoulder_lift","elbow_flex","wrist_flex","wrist_roll","gripper"]

stage = omni.usd.get_context().get_stage()
app = omni.kit.app.get_app()
tl = omni.timeline.get_timeline_interface()
robot = next(c for c in stage.GetPrimAtPath("/World").GetChildren() if "so101" in c.GetName().lower())
jprims = {}
for p in stage.Traverse():
    if str(p.GetPath()).startswith(str(robot.GetPath())) and p.IsA(UsdPhysics.RevoluteJoint) and p.GetName() in JOINTS:
        jprims[p.GetName()] = p
duck = stage.GetPrimAtPath("/World/Duckiebot")

def set_pose(prim, t, yaw):
    x = UsdGeom.Xformable(prim); x.ClearXformOpOrder()
    x.AddTranslateOp().Set(Gf.Vec3d(*t)); x.AddRotateXYZOp().Set(Gf.Vec3f(0, 0, yaw))

def apply(q):
    for n, v in zip(JOINTS, q):
        d = UsdPhysics.DriveAPI.Get(jprims[n], "angular") or UsdPhysics.DriveAPI.Apply(jprims[n], "angular")
        (d.GetTargetPositionAttr() or d.CreateTargetPositionAttr()).Set(math.degrees(v))

async def frames(n):
    for _ in range(n):
        await app.next_update_async()

async def move(a, b, secs):
    n = max(1, int(secs * 60))
    for i in range(1, n + 1):
        s = i / n; s = 3*s*s - 2*s*s*s
        apply([x + (y - x) * s for x, y in zip(a, b)])
        await app.next_update_async()

def cube_pos():
    from omni.physx import get_physx_interface
    r = get_physx_interface().get_rigidbody_transformation("/World/red_cube")
    return r["position"]

async def one(name, dx, dy):
    tl.stop(); await frames(30)
    dock = (BASE[0] + dx, BASE[1] + dy, 0.0)
    set_pose(duck, dock, 90.0)
    apply(W["q0_ready"])
    await frames(10)
    tl.play(); await frames(60)
    for a, b, sec, wait in SEQ:
        await move(W[a], W[b], sec)
        await frames(int(wait * 60))
    await frames(60)
    c = cube_pos()
    cx, cy = dock[0], dock[1] - 0.03          # 적재함 중심 (차 진행방향 +Y, 적재함은 차 중심 뒤 3cm)
    inside = abs(c[0] - cx) < 0.05 and abs(c[1] - cy) < 0.05 and 0.06 < c[2] < 0.13
    res = "SUCCESS" if inside else "FAIL"
    print(f"[sweep] {name:9s} 도킹({dock[0]:.2f}, {dock[1]:.2f})  큐브({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f})  -> {res}")
    return name, dx, dy, res, c

async def main():
    print(f"[sweep] 시작: {len(CASES)}가지 위치, 약 {len(CASES)*40//60}분. 화면을 건드리지 마세요.")
    results = []
    for name, dx, dy in CASES:
        try:
            results.append(await one(name, dx, dy))
        except Exception as e:
            print(f"[sweep] {name} 오류: {e}")
    tl.stop(); await frames(30)
    set_pose(duck, START_POS, 0.0)
    apply(W["q0_ready"])
    print("=" * 70)
    print("[sweep] 결과 표 (dx = 좌우, dy = 앞뒤, 단위 cm)")
    for name, dx, dy, res, c in results:
        print(f"   {name:9s}  dx {dx*100:+.0f}  dy {dy*100:+.0f}   {res}")
    print("[sweep] 끝. 더키봇은 출발 위치로 되돌림. 이 표를 그대로 보내 주세요.")

asyncio.ensure_future(main())
