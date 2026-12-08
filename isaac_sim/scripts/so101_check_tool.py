"""
so101_check_tool.py - Isaac Sim 6.2 Script Editor 용 SO-101 확인 도구
(Window -> Script Editor 에 붙여넣고, 아래 ACTION 만 바꿔서 Run / Ctrl+Enter)

ACTION 종류
  "setup"   : SO-101 위치(1.74, 1.07, 0, Z 180도) 배치 + 빨간 큐브 생성 + 큐브/그리퍼 마찰 설정
  "dock"    : Duckiebot 을 도킹 목표 위치 (1.5, 1.10), +Y 방향으로 옮김 (확인용)
  "undock"  : Duckiebot 을 출발 위치 (0.1, 0, 0), +X 방향으로 되돌림
  "pose"    : POSE_NAME 경로점 자세로 SO-101 관절 목표값 설정 (▶ Play 중에 실행하면 팔이 움직임)
  "gripper" : GRIPPER_TEST_DEG 각도로 그리퍼만 움직임 (열림/닫힘 방향 확인용)
  "measure" : ▶ Play 중에 실제 집게·큐브 좌표 출력
  "run_all" : ▶ Play 중에 실행하면 q0→q1→내리기→집기→들기→이동→놓기→q0 를 3차 보간으로 천천히 자동 실행 + 성공 판정
"""

ACTION = "setup"
POSE_NAME = "q0_ready"        # q0_ready, q1_approach, q2_grasp, q3_lift, q4_move, q5_release
GRIPPER_TEST_DEG = 57.3       # 그리퍼 방향 확인용 (예: 57.3 = 1.0 rad, 0 = 0 rad)

# 경로점 (단위 rad, so101_waypoints.json v1 과 동일). 검증 후 여기 값을 고쳐서 다시 실행하면 됨.
WAYPOINTS = {
    "q0_ready":    [-1.096, -1.482,  0.083, 1.600, 0.0, 1.0],
    "q1_approach": [-1.763, -0.024, -0.040, 1.499, 0.0, 1.0],
    "q2_grasp":    [-1.763,  0.240,  0.139, 1.192, 0.0, 0.0],
    "q2_down":     [-1.763,  0.240,  0.139, 1.192, 0.0, 1.0],
    "q3_lift":     [-1.763, -0.338, -0.245, 1.618, 0.0, 0.0],
    "q4_move":     [ 0.000, -0.358, -0.228, 1.621, 0.0, 0.0],
    "q5_release":  [ 0.000, -0.187, -0.060, 1.549, 0.0, 1.0],
}
JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]

ROBOT_POS = (1.74, 1.07, 0.0)
ROBOT_YAW = 180.0
CUBE_POS = (1.7429, 0.852, 0.015)
CUBE_YAW = 3.4
DOCK_POS = (1.5, 1.10, 0.0)
START_POS = (0.1, 0.0, 0.0)

import math
from pxr import UsdGeom, UsdPhysics, UsdShade, Gf, Sdf
import omni.usd
try:
    from pxr import PhysxSchema
except ImportError:
    PhysxSchema = None

stage = omni.usd.get_context().get_stage()


def set_pose(prim, t, yaw_deg):
    x = UsdGeom.Xformable(prim)
    x.ClearXformOpOrder()
    x.AddTranslateOp().Set(Gf.Vec3d(*t))
    x.AddRotateXYZOp().Set(Gf.Vec3f(0, 0, yaw_deg))


def find_robot():
    world = stage.GetPrimAtPath("/World")
    for child in world.GetChildren():
        if "so101" in child.GetName().lower():
            return child
    raise RuntimeError("/World 아래에 이름에 'so101' 이 들어간 프림이 없어요. URDF 임포트를 먼저 하세요.")


def find_joints(robot):
    found = {}
    for p in stage.Traverse():
        if not str(p.GetPath()).startswith(str(robot.GetPath())):
            continue
        if p.IsA(UsdPhysics.RevoluteJoint) and p.GetName() in JOINTS:
            found[p.GetName()] = p
    missing = [j for j in JOINTS if j not in found]
    if missing:
        print("[경고] 찾지 못한 관절:", missing)
    return found


def set_target_deg(joint_prim, deg):
    drive = UsdPhysics.DriveAPI.Get(joint_prim, "angular")
    if not drive:
        drive = UsdPhysics.DriveAPI.Apply(joint_prim, "angular")
    attr = drive.GetTargetPositionAttr() or drive.CreateTargetPositionAttr()
    attr.Set(float(deg))


def physics_mat(path, sf, df, rest):
    mat = UsdShade.Material.Define(stage, path)
    api = UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
    api.CreateStaticFrictionAttr(sf)
    api.CreateDynamicFrictionAttr(df)
    api.CreateRestitutionAttr(rest)
    if PhysxSchema is not None:
        try:
            px = PhysxSchema.PhysxMaterialAPI.Apply(mat.GetPrim())
            px.CreateFrictionCombineModeAttr("max")
            px.CreateRestitutionCombineModeAttr("min")
        except Exception:
            pass
    return mat


def bind_physics(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat, UsdShade.Tokens.weakerThanDescendants, "physics")


if ACTION == "setup":
    robot = find_robot()
    set_pose(robot, ROBOT_POS, ROBOT_YAW)
    print("[setup] SO-101 배치:", robot.GetPath(), ROBOT_POS, "Z", ROBOT_YAW)

    # Fix Base Link 로 생긴 월드 고정 관절이 있으면 새 위치로 맞춤 (안 하면 Play 때 원점으로 끌려감)
    half = math.radians(ROBOT_YAW) / 2.0
    for p in stage.Traverse():
        if not str(p.GetPath()).startswith(str(robot.GetPath())) or not p.IsA(UsdPhysics.FixedJoint):
            continue
        fj = UsdPhysics.FixedJoint(p)
        if not fj.GetBody0Rel().GetTargets():
            fj.CreateLocalPos0Attr().Set(Gf.Vec3f(*ROBOT_POS))
            fj.CreateLocalRot0Attr().Set(Gf.Quatf(math.cos(half), 0, 0, math.sin(half)))
            print("[setup] 월드 고정 관절 위치 갱신:", p.GetPath())

    grip_mat = physics_mat("/World/PhysicsMaterials/grip_mat", 1.5, 1.2, 0.0)

    cube_path = "/World/red_cube"
    if stage.GetPrimAtPath(cube_path):
        stage.RemovePrim(cube_path)
    cube = UsdGeom.Cube.Define(stage, cube_path)
    cube.CreateSizeAttr(0.03)
    cube.CreateExtentAttr([Gf.Vec3f(-0.015, -0.015, -0.015), Gf.Vec3f(0.015, 0.015, 0.015)])
    cube.CreateDisplayColorAttr([Gf.Vec3f(0.9, 0.05, 0.05)])
    set_pose(cube.GetPrim(), CUBE_POS, CUBE_YAW)
    UsdPhysics.RigidBodyAPI.Apply(cube.GetPrim())
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    UsdPhysics.MassAPI.Apply(cube.GetPrim()).CreateMassAttr(0.03)
    bind_physics(cube.GetPrim(), grip_mat)
    print("[setup] 큐브 생성:", CUBE_POS)

    n = 0
    for p in stage.Traverse():
        if str(p.GetPath()).startswith(str(robot.GetPath())) and p.GetName() in ("gripper_link", "moving_jaw_so101_v1_link"):
            bind_physics(p, grip_mat)
            n += 1
    print(f"[setup] 그리퍼 마찰 1.5/1.2, 탄성 0 적용: {n}개 링크")

    joints = find_joints(robot)
    print("[setup] 찾은 관절:", list(joints.keys()))
    for name in JOINTS:
        if name in joints:
            j = UsdPhysics.RevoluteJoint(joints[name])
            lo, hi = j.GetLowerLimitAttr().Get(), j.GetUpperLimitAttr().Get()
            print(f"   {name:14s} limit {lo} ~ {hi} (deg)")
            # 관절 drive: Position 제어 (가이드 값 Stiffness 1000, Damping 100)
            drive = UsdPhysics.DriveAPI.Get(joints[name], "angular") or UsdPhysics.DriveAPI.Apply(joints[name], "angular")
            (drive.GetTypeAttr() or drive.CreateTypeAttr()).Set("force")
            (drive.GetStiffnessAttr() or drive.CreateStiffnessAttr()).Set(1000.0)
            (drive.GetDampingAttr() or drive.CreateDampingAttr()).Set(100.0)
    print("[setup] 6개 관절 drive: Stiffness 1000, Damping 100 적용")

    # 집게 충돌 모양: 기본 convex hull 은 집게 사이 빈 공간까지 막아 버림 -> convexDecomposition 으로 변경
    from pxr import Usd
    # 잠긴(instanceable) 집게 부품의 잠금 해제
    unlocked = set()
    for _round in range(5):                      # 중첩 잠금 대비 여러 번
        to_unlock = []
        for p in list(stage.Traverse(Usd.TraverseInstanceProxies())):
            sp = str(p.GetPath())
            if sp.startswith(str(robot.GetPath())) and "/gripper_link" in sp and p.IsInstanceProxy():
                q = p
                while q and q.IsValid() and not q.IsInstance():
                    q = q.GetParent()
                if q and q.IsValid() and q.IsInstance():
                    to_unlock.append(q.GetPath())
        to_unlock = sorted(set(to_unlock), key=lambda x: len(str(x)))
        if not to_unlock:
            break
        for path in to_unlock:                    # 목록을 다 모은 뒤에 잠금 해제
            pr = stage.GetPrimAtPath(path)
            if pr and pr.IsValid() and pr.IsInstance():
                pr.SetInstanceable(False)
                unlocked.add(str(path))
    print(f"[setup] GRIPPER_UNLOCK count={len(unlocked)}")
    seen, changed, proxy = 0, 0, 0
    for p in list(stage.Traverse(Usd.TraverseInstanceProxies())):
        sp = str(p.GetPath())
        if not sp.startswith(str(robot.GetPath())) or "/gripper_link" not in sp:
            continue
        if p.HasAPI(UsdPhysics.CollisionAPI) and p.IsA(UsdGeom.Mesh):
            seen += 1
            if p.IsInstanceProxy():
                proxy += 1
                continue
            UsdPhysics.MeshCollisionAPI.Apply(p).CreateApproximationAttr().Set("convexDecomposition")
            changed += 1
    print(f"[setup] GRIPPER_COLLISION found={seen} changed={changed} locked={proxy}")

elif ACTION in ("dock", "undock"):
    duck = stage.GetPrimAtPath("/World/Duckiebot")
    if ACTION == "dock":
        set_pose(duck, DOCK_POS, 90.0)
        print("[dock] Duckiebot -> 도킹 목표", DOCK_POS, "+Y 방향")
    else:
        set_pose(duck, START_POS, 0.0)
        print("[undock] Duckiebot -> 출발 위치", START_POS, "+X 방향")

elif ACTION == "pose":
    robot = find_robot()
    joints = find_joints(robot)
    q = WAYPOINTS[POSE_NAME]
    for name, rad in zip(JOINTS, q):
        if name in joints:
            set_target_deg(joints[name], math.degrees(rad))
    print(f"[pose] {POSE_NAME} 설정 (deg):", [round(math.degrees(v), 1) for v in q])

elif ACTION == "gripper":
    robot = find_robot()
    joints = find_joints(robot)
    set_target_deg(joints["gripper"], GRIPPER_TEST_DEG)
    print(f"[gripper] 목표 {GRIPPER_TEST_DEG} deg")

elif ACTION == "run_all":
    import asyncio
    import omni.kit.app
    robot = find_robot()
    joints = find_joints(robot)
    app = omni.kit.app.get_app()
    W = WAYPOINTS
    OPEN = math.degrees(W["q0_ready"][5])

    def deg(q):
        return [math.degrees(v) for v in q]

    def apply(qdeg):
        for name, d in zip(JOINTS, qdeg):
            if name in joints:
                set_target_deg(joints[name], d)

    async def move(a, b, secs):
        n = max(1, int(secs * 60))
        for i in range(1, n + 1):
            s = i / n
            s = 3 * s * s - 2 * s * s * s          # 3차 보간 (시작·끝 속도 0)
            apply([x + (y - x) * s for x, y in zip(a, b)])
            await app.next_update_async()

    async def wait(secs):
        for _ in range(int(secs * 60)):
            await app.next_update_async()

    def cube_pos():
        try:
            from omni.physx import get_physx_interface
            r = get_physx_interface().get_rigidbody_transformation("/World/red_cube")
            return r["position"]
        except Exception:
            t = UsdGeom.XformCache().GetLocalToWorldTransform(stage.GetPrimAtPath("/World/red_cube")).ExtractTranslation()
            return (t[0], t[1], t[2])

    async def run():
        q0 = deg(W["q0_ready"]); q1 = deg(W["q1_approach"]); q2 = deg(W["q2_down"])
        q2c = deg(W["q2_grasp"]); q3 = deg(W["q3_lift"]); q4 = deg(W["q4_move"]); q5 = deg(W["q5_release"])
        q4o = q4[:5] + [OPEN]
        print("[run_all] 시작: q0 로 이동"); apply(q0); await wait(2.0)
        print("[run_all] q1 접근");          await move(q0, q1, 2.0); await wait(0.5)
        print("[run_all] 내리기 (집게 열림)"); await move(q1, q2, 1.5); await wait(0.5)
        print("[run_all] 집기");             await move(q2, q2c, 1.0); await wait(1.0)
        c = cube_pos(); print(f"[run_all]   집은 직후 큐브 ({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f})")
        print("[run_all] 들기");             await move(q2c, q3, 2.0); await wait(0.5)
        c = cube_pos(); print(f"[run_all]   든 직후 큐브 ({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f})  <- z 가 0.1 이상이면 들기 성공")
        print("[run_all] 이동");             await move(q3, q4, 2.5); await wait(0.5)
        print("[run_all] 내려놓기");         await move(q4, q5, 1.5); await wait(0.5)
        print("[run_all] 놓기 (집게 열기)"); await move(q5, q5[:5] + [OPEN], 1.0); await wait(1.0)
        print("[run_all] 복귀");             await move(q5[:5] + [OPEN], q4o, 1.0); await move(q4o, q0, 2.0); await wait(1.0)
        c = cube_pos()
        inside = (abs(c[0] - DOCK_POS[0]) < 0.05 and abs(c[1] - (DOCK_POS[1] - 0.03)) < 0.05 and c[2] < 0.13)
        print(f"[run_all] 최종 큐브 ({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f})")
        print("[run_all] 결과:", "SUCCESS - 적재함 안" if inside else "FAIL - 적재함 밖")

    asyncio.ensure_future(run())
    print("[run_all] 자동 실행 시작 (약 25초). 화면을 지켜보세요.")

elif ACTION == "probe":
    # ▶ Play 중, q2_down 자세에서 실행: 고정 집게 끝 / 움직이는 집게 끝 / 큐브 위치 출력
    robot = find_robot()
    xc = UsdGeom.XformCache()
    gl = jl = None
    for p in stage.Traverse():
        if not str(p.GetPath()).startswith(str(robot.GetPath())):
            continue
        if p.GetName() == "gripper_link":
            gl = p
        if p.GetName() == "moving_jaw_so101_v1_link":
            jl = p
    Mg = xc.GetLocalToWorldTransform(gl)
    Mj = xc.GetLocalToWorldTransform(jl)
    fixed_tip = Mg.Transform(Gf.Vec3d(-0.0102, -0.0002, -0.1032))
    jaw_tip = Mj.Transform(Gf.Vec3d(-0.0114, -0.0820, 0.0189))
    origin = Mg.Transform(Gf.Vec3d(0, 0, 0))
    zax = Mg.Transform(Gf.Vec3d(0, 0, 1)) - origin
    xax = Mg.Transform(Gf.Vec3d(1, 0, 0)) - origin
    try:
        from omni.physx import get_physx_interface
        c = get_physx_interface().get_rigidbody_transformation("/World/red_cube")["position"]
    except Exception:
        c = xc.GetLocalToWorldTransform(stage.GetPrimAtPath("/World/red_cube")).ExtractTranslation()
    print(f"[probe] FIXED ({fixed_tip[0]:.4f}, {fixed_tip[1]:.4f}, {fixed_tip[2]:.4f})")
    print(f"[probe] JAW   ({jaw_tip[0]:.4f}, {jaw_tip[1]:.4f}, {jaw_tip[2]:.4f})")
    print(f"[probe] CUBE  ({c[0]:.4f}, {c[1]:.4f}, {c[2]:.4f})")
    print(f"[probe] ZAX   ({zax[0]:.3f}, {zax[1]:.3f}, {zax[2]:.3f})  XAX ({xax[0]:.3f}, {xax[1]:.3f}, {xax[2]:.3f})")

elif ACTION == "measure":
    # ▶ Play 중에 실행: 실제 물리 위치를 출력
    robot = find_robot()
    try:
        from omni.physx import get_physx_interface
        px = get_physx_interface()
    except Exception:
        px = None
    names = ["base_link", "gripper_link", "gripper_frame_link", "moving_jaw_so101_v1_link"]
    targets = []
    for p in stage.Traverse():
        if str(p.GetPath()).startswith(str(robot.GetPath())) and p.GetName() in names:
            targets.append(p)
    targets.append(stage.GetPrimAtPath("/World/red_cube"))
    xc = UsdGeom.XformCache()
    for p in targets:
        if not p:
            continue
        line = f"[measure] {p.GetName():26s}"
        got = False
        if px is not None:
            try:
                r = px.get_rigidbody_transformation(str(p.GetPath()))
                if r and r.get("ret_val", False):
                    pos = r["position"]
                    line += f" physx=({pos[0]:.4f}, {pos[1]:.4f}, {pos[2]:.4f})"
                    got = True
            except Exception:
                pass
        t = xc.GetLocalToWorldTransform(p).ExtractTranslation()
        line += f" usd=({t[0]:.4f}, {t[1]:.4f}, {t[2]:.4f})"
        print(line)
    print("[measure] 끝 - 이 출력 줄들을 그대로 보내 주세요")

else:
    print("ACTION 값을 확인하세요:", ACTION)
