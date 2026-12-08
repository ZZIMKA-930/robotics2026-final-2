# fix_line_material.py  (Isaac Sim Script Editor, Stop/Play 상관없이 실행 가능 -> 실행 후 Ctrl+S)
#
# 문제: 검은 라인 재질(mat_black)이 조명을 반사해서 카메라에 연한 회색(밝기 ~167)으로 찍힘
#       -> 바닥(~228)과 대비가 작아 line_follower 의 std<12 규칙에 걸려 '라인 없음' 처리
# 조치: 라인 재질을 반사 없는 무광 검정으로 변경 (OmniPBR / UsdPreviewSurface 둘 다 처리)

import omni.usd
from pxr import Usd, Gf, Sdf

MAT_PATHS = ["/World/Looks/mat_black"]
stage = omni.usd.get_context().get_stage()

def setv(prim, name, value, vtype):
    a = prim.GetAttribute(name)
    if not a:
        a = prim.CreateAttribute(name, vtype)
    a.Set(value)

for mp in MAT_PATHS:
    mat = stage.GetPrimAtPath(mp)
    if not mat.IsValid():
        print(f"[line] {mp} 없음 - Stage 의 Looks 아래 검은 라인 재질 이름을 알려 줘")
        continue
    for sh in Usd.PrimRange(mat):
        if sh.GetTypeName() != "Shader":
            continue
        names = [a.GetName() for a in sh.GetAttributes()]
        src = sh.GetAttribute("info:mdl:sourceAsset")
        is_mdl = any(n.startswith("inputs:diffuse_color_constant") for n in names) or (src and "OmniPBR" in str(src.Get()))
        if is_mdl:
            setv(sh, "inputs:diffuse_color_constant", Gf.Vec3f(0.01, 0.01, 0.01), Sdf.ValueTypeNames.Color3f)
            setv(sh, "inputs:reflection_roughness_constant", 1.0, Sdf.ValueTypeNames.Float)
            setv(sh, "inputs:specular_level", 0.0, Sdf.ValueTypeNames.Float)
            setv(sh, "inputs:metallic_constant", 0.0, Sdf.ValueTypeNames.Float)
            print(f"[line] OmniPBR 무광 검정 적용: {sh.GetPath()}")
        else:
            setv(sh, "inputs:diffuseColor", Gf.Vec3f(0.01, 0.01, 0.01), Sdf.ValueTypeNames.Color3f)
            setv(sh, "inputs:roughness", 1.0, Sdf.ValueTypeNames.Float)
            setv(sh, "inputs:metallic", 0.0, Sdf.ValueTypeNames.Float)
            setv(sh, "inputs:useSpecularWorkflow", 1, Sdf.ValueTypeNames.Int)
            setv(sh, "inputs:specularColor", Gf.Vec3f(0, 0, 0), Sdf.ValueTypeNames.Color3f)
            print(f"[line] PreviewSurface 무광 검정 적용: {sh.GetPath()}")
print("[line] 완료 -> Play 상태에서 cam_snapshot.py 로 std 다시 확인 -> 좋아지면 Ctrl+S")
