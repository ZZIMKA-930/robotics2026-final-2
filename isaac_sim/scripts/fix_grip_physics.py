# fix_grip_physics.py  (Isaac Sim Script Editor 에서 실행, 반드시 Stop 상태에서 -> 실행 후 Ctrl+S)
#
# 증상: 집게가 큐브를 집을 때 큐브가 집게 속으로 파고들어(겹침) 갇히거나, 집게가 부들부들 떨림
# 원인: 그리퍼 목표가 0.0 rad(완전히 닫힘)인데 큐브(3 cm)가 막고 있어서,
#       Stiffness 1000 짜리 관절이 제한 없는 힘으로 큐브를 계속 짓누름 -> 물리 엔진이 겹침을 못 풀어냄
# 조치 (경로점·토픽·팀원 코드는 그대로):
#   1) 그리퍼 관절의 최대 힘(maxForce) 제한  -> 큐브를 쥐는 힘은 충분, 짓눌러 파고들 힘은 없음
#   2) 팔·큐브 물리 계산 반복 횟수 증가     -> 접촉을 더 정확하게 풂
#   3) 큐브 CCD + 최대 밀어내기 속도 제한   -> 겹쳤을 때 튕겨 나가거나 박히지 않게

import omni.usd
from pxr import Usd, UsdPhysics
try:
    from pxr import PhysxSchema
except ImportError:
    PhysxSchema = None

GRIP_MAX_FORCE = 1.0      # N·m. 큐브(0.03 kg) 들기에 필요한 건 약 0.01 N·m 라서 충분히 여유 있음
SOLVER_POS_ITERS = 32
SOLVER_VEL_ITERS = 4

stage = omni.usd.get_context().get_stage()
robot = None
for c in stage.GetPrimAtPath("/World").GetChildren():
    if "so101" in c.GetName().lower():
        robot = c
        break
if robot is None:
    raise RuntimeError("/World 아래 so101 로봇 없음")

# 1) 그리퍼 관절 최대 힘 제한
grip = None
for p in Usd.PrimRange(robot):
    if p.IsA(UsdPhysics.RevoluteJoint) and p.GetName() == "gripper":
        grip = p
        break
if grip is None:
    raise RuntimeError("gripper 관절을 못 찾음")
drv = UsdPhysics.DriveAPI.Get(grip, "angular") or UsdPhysics.DriveAPI.Apply(grip, "angular")
old = drv.GetMaxForceAttr().Get() if drv.GetMaxForceAttr() else None
(drv.GetMaxForceAttr() or drv.CreateMaxForceAttr()).Set(GRIP_MAX_FORCE)
print(f"[fix] gripper maxForce: {old} -> {GRIP_MAX_FORCE}")

if PhysxSchema is None:
    print("[fix] PhysxSchema 없음 - 2), 3) 생략")
else:
    # 2) 팔 articulation 반복 횟수
    n = 0
    for p in Usd.PrimRange(robot):
        if p.HasAPI(UsdPhysics.ArticulationRootAPI):
            api = PhysxSchema.PhysxArticulationAPI.Apply(p)
            api.CreateSolverPositionIterationCountAttr().Set(SOLVER_POS_ITERS)
            api.CreateSolverVelocityIterationCountAttr().Set(SOLVER_VEL_ITERS)
            print(f"[fix] 팔 solver iterations {SOLVER_POS_ITERS}/{SOLVER_VEL_ITERS}: {p.GetPath()}")
            n += 1
    if n == 0:
        print("[fix] 경고: 팔 articulation root 를 못 찾음")

    # 3) 큐브
    cube = stage.GetPrimAtPath("/World/red_cube")
    if cube.IsValid():
        rb = PhysxSchema.PhysxRigidBodyAPI.Apply(cube)
        rb.CreateSolverPositionIterationCountAttr().Set(SOLVER_POS_ITERS)
        rb.CreateSolverVelocityIterationCountAttr().Set(SOLVER_VEL_ITERS)
        rb.CreateEnableCCDAttr().Set(True)
        rb.CreateMaxDepenetrationVelocityAttr().Set(0.5)
        print("[fix] 큐브: solver 32/4, CCD 켬, 최대 밀어내기 속도 0.5 m/s")
    else:
        print("[fix] 경고: /World/red_cube 없음")

print("[fix] 완료 -> Ctrl+S 로 저장 후 Play 해서 시험")
