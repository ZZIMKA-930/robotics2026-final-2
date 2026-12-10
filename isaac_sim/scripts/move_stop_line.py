# move_stop_line.py  (Isaac Sim Script Editor, Stop 상태에서 Run -> A/C 재측정 후 좋으면 Ctrl+S)
#
# 이유: 감속 0.04 적용 후 정지 위치가 매번 목표(y=1.10)보다 +3.2~3.5 cm 더 감 (A 2회, C 1회)
# 조치: 빨간 정지선을 진행 반대 방향(-Y)으로 SHIFT 만큼 당김 -> 같은 거리만큼 일찍 멈춤
# 되돌리기: SHIFT = +0.033 으로 바꿔 한 번 더 Run

import omni.usd
from pxr import UsdGeom, Gf

SHIFT = -0.033          # m, 진행 방향(+Y) 반대로 3.3 cm
PATH = "/World/stop_line"

stage = omni.usd.get_context().get_stage()
prim = stage.GetPrimAtPath(PATH)
if not prim.IsValid():
    print(f"[stop] {PATH} 없음 - Stage 에서 정지선 이름 확인")
else:
    xf = UsdGeom.Xformable(prim)
    op = None
    for o in xf.GetOrderedXformOps():
        if o.GetOpType() == UsdGeom.XformOp.TypeTranslate:
            op = o
            break
    if op is None:
        op = xf.AddTranslateOp()
        op.Set(Gf.Vec3d(0, 0, 0))
    old = Gf.Vec3d(op.Get())
    new = Gf.Vec3d(old[0], old[1] + SHIFT, old[2])
    op.Set(new)
    print(f"[stop] 정지선 이동: y {old[1]:.4f} -> {new[1]:.4f}  (x {old[0]:.4f}, z {old[2]:.4f})")
    print("[stop] 이제 A 를 place -> Play -> 런치 -> measure 로 확인")
