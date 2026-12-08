# fix_arm_variant.py  (Isaac Sim Script Editor, Stop 상태에서 Run -> 확인 후 Ctrl+S)
# 원인: so101_new_calib 의 Physics variant 선택이 '' (비어 있음) -> 링크/관절/ArticulationRoot 전부 비활성
# 조치: Physics variant = 'physx' 로 선택하고 결과 확인

import omni.usd
from pxr import Usd, UsdPhysics

stage = omni.usd.get_context().get_stage()
arm = stage.GetPrimAtPath("/World/so101_new_calib")
stage.SetEditTarget(stage.GetRootLayer())
arm.GetVariantSets().GetVariantSet("Physics").SetVariantSelection("physx")
print("[arm] Physics variant ->", arm.GetVariantSets().GetVariantSelection("Physics"))

bodies = joints = 0
roots = []
for p in Usd.PrimRange(arm, Usd.TraverseInstanceProxies()):
    if p.HasAPI(UsdPhysics.RigidBodyAPI):
        bodies += 1
    if p.IsA(UsdPhysics.Joint):
        joints += 1
    if p.HasAPI(UsdPhysics.ArticulationRootAPI):
        roots.append(str(p.GetPath()))
print(f"[arm] rigid body {bodies} / joint {joints} / root {roots}")
print("[arm] body>0 이고 root 가 base_link 면 성공 -> Ctrl+S 후 Play")
