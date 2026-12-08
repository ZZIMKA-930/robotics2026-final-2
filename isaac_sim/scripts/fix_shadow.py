# fix_shadow.py  (Isaac Sim Script Editor -> Run -> Ctrl+S)
#
# 문제: Duckiebot 자기 그림자가 카메라 아래쪽 ROI에 검게 찍혀서 line_follower 가 그림자를 라인으로 따라감
#       (R2 L 케이스: 반바퀴 탐색 후 조명을 등지자 그림자를 쫓아 무한 직진)
# 조치: Duckiebot / SO101 팔의 모든 Mesh 에 primvars:doNotCastShadows = True (RTX 렌더 그림자 끔, 물리 영향 없음)

import omni.usd
from pxr import Usd, UsdGeom, Sdf

ROOTS = ["/World/Duckiebot", "/World/so101_new_calib"]
stage = omni.usd.get_context().get_stage()

total = 0
for root in ROOTS:
    rp = stage.GetPrimAtPath(root)
    if not rp.IsValid():
        print(f"[shadow] {root} 없음, 건너뜀")
        continue
    n = 0
    for p in Usd.PrimRange(rp, Usd.TraverseInstanceProxies()):
        if not p.IsA(UsdGeom.Gprim):
            continue
        if p.IsInstanceProxy():
            continue
        pv = UsdGeom.PrimvarsAPI(p).CreatePrimvar("doNotCastShadows", Sdf.ValueTypeNames.Bool, UsdGeom.Tokens.constant)
        pv.Set(True)
        n += 1
    # 부모에도 걸어 두면 인스턴스 안쪽 메시까지 상속됨
    UsdGeom.PrimvarsAPI(rp).CreatePrimvar("doNotCastShadows", Sdf.ValueTypeNames.Bool, UsdGeom.Tokens.constant).Set(True)
    print(f"[shadow] {root}: 메시 {n}개 그림자 끔")
    total += n
print(f"[shadow] 완료 (총 {total}개) -> 카메라로 그림자 사라졌는지 확인 후 Ctrl+S")
