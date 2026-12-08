"""
build_duckiebot.py  -  Isaac Sim 6.2 Script Editor 용 Duckiebot 생성 스크립트
(Window -> Script Editor 에 붙여넣고 Run / Ctrl+Enter)

기능 사양 (팀원 2와 공유한 값 - 바꾸지 말 것)
  - 바퀴 반경 r = 0.0325 m, 폭 0.024 m, 윤거 L = 0.17 m (Y = +/-0.085)
  - 바퀴 중심 X = 0.03 m (Duckiebot 기준)
  - chassis 0.18 x 0.14 x 0.06 m, 질량 1.2 kg, 바퀴 각 0.15 kg
  - caster 반경 0.015 m (마찰 0)
  - 관절: joint_wheel_left / joint_wheel_right (Revolute, Axis Y)
          Angular Drive  Stiffness 0, Damping 100, Max Force 10
  - 전방 카메라: chassis 기준 (0.09, 0, 0.065), 아래로 30도, Focal 18 mm
  - 적재함 내부 0.10 x 0.10 x 0.04 m, LED red/green/blue

외형 디자인 (충돌 없음, 보기용)
  - 그래파이트 차체 + 옐로 상판/펜더/허브 + 화이트 적재함
  - 앞뒤 고무 범퍼, 헤드라이트, 카메라 하우징·마스트, 작은 오리 마스코트
  - 바퀴 허브의 가로 막대: 회전 방향을 눈으로 확인하는 용도

다시 실행하면 기존 /World/Duckiebot 을 지우고 새로 만든다.
"""

from pxr import Usd, UsdGeom, UsdShade, UsdPhysics, Sdf, Gf
import omni.usd

try:
    from pxr import PhysxSchema
except ImportError:
    PhysxSchema = None

# ------------------------------------------------------------------
# 조정 가능한 값
# ------------------------------------------------------------------
START_POS = (0.1, 0.0, 0.0)     # Duckiebot 출발 위치 (라인 line_01 위, +X 방향)
CHASSIS_MASS = 1.2
WHEEL_MASS = 0.15
WHEEL_R = 0.0325
WHEEL_W = 0.024
HALF_L = 0.085                  # 윤거 L/2
WHEEL_X = 0.03
CHASSIS_Z = 0.055               # chassis 중심 높이 (바닥 기준)
DRIVE_STIFFNESS = 0.0
DRIVE_DAMPING = 100.0
DRIVE_MAX_FORCE = 10.0

ROOT = "/World/Duckiebot"
CH = ROOT + "/chassis"
LOOKS = "/World/Looks"
PHYS_MATS = "/World/PhysicsMaterials"

stage = omni.usd.get_context().get_stage()

mpu = UsdGeom.GetStageMetersPerUnit(stage)
if abs(mpu - 1.0) > 1e-6:
    print(f"[경고] 스테이지 단위가 미터가 아닙니다 (metersPerUnit={mpu}). 크기가 틀어질 수 있어요.")

# 재실행 대비: 기존 모델 삭제
if stage.GetPrimAtPath(ROOT):
    stage.RemovePrim(ROOT)

# 물리 씬이 없으면 생성
if not any(p.IsA(UsdPhysics.Scene) for p in stage.Traverse()):
    scene = UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")
    scene.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    scene.CreateGravityMagnitudeAttr(9.81)

# ------------------------------------------------------------------
# 도우미 함수
# ------------------------------------------------------------------
def xform_ops(prim, t=None, r=None, s=None):
    x = UsdGeom.Xformable(prim)
    x.ClearXformOpOrder()
    if t is not None:
        x.AddTranslateOp().Set(Gf.Vec3d(*t))
    if r is not None:
        x.AddRotateXYZOp().Set(Gf.Vec3f(*r))
    if s is not None:
        x.AddScaleOp().Set(Gf.Vec3f(*s))


def fix_extent(gprim):
    try:
        ext = UsdGeom.Boundable.ComputeExtentFromPlugins(
            UsdGeom.Boundable(gprim.GetPrim()), Usd.TimeCode.Default())
        if ext:
            gprim.CreateExtentAttr(ext)
    except Exception:
        pass


_mats = {}
def visual_mat(name, color, rough=0.5, metal=0.0, emissive=None):
    if name in _mats:
        return _mats[name]
    path = f"{LOOKS}/duckie_{name}"
    mat = UsdShade.Material.Define(stage, path)
    sh = UsdShade.Shader.Define(stage, path + "/Shader")
    sh.CreateIdAttr("UsdPreviewSurface")
    sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
    sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
    if emissive is not None:
        sh.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
    mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    _mats[name] = mat
    return mat


def bind(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)


def physics_mat(name, static_f, dynamic_f, restitution, combine):
    path = f"{PHYS_MATS}/{name}"
    mat = UsdShade.Material.Define(stage, path)
    api = UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
    api.CreateStaticFrictionAttr(static_f)
    api.CreateDynamicFrictionAttr(dynamic_f)
    api.CreateRestitutionAttr(restitution)
    if PhysxSchema is not None:
        try:
            px = PhysxSchema.PhysxMaterialAPI.Apply(mat.GetPrim())
            px.CreateFrictionCombineModeAttr(combine)
            px.CreateRestitutionCombineModeAttr("min")
        except Exception as e:
            print("[참고] combine mode 설정 생략:", e)
    return mat


def bind_physics(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(
        mat, UsdShade.Tokens.weakerThanDescendants, "physics")


def collide(prim):
    UsdPhysics.CollisionAPI.Apply(prim)


def cube(path, t, s, mat=None, collider=False, r=None):
    g = UsdGeom.Cube.Define(stage, path)
    g.CreateSizeAttr(1.0)               # 기본값 2 이므로 1로 고정 -> Scale = 실제 크기(m)
    fix_extent(g)
    xform_ops(g.GetPrim(), t=t, r=r, s=s)
    if mat: bind(g.GetPrim(), mat)
    if collider: collide(g.GetPrim())
    return g.GetPrim()


def sphere(path, t, radius, mat=None, collider=False):
    g = UsdGeom.Sphere.Define(stage, path)
    g.CreateRadiusAttr(radius)
    fix_extent(g)
    xform_ops(g.GetPrim(), t=t)
    if mat: bind(g.GetPrim(), mat)
    if collider: collide(g.GetPrim())
    return g.GetPrim()


def cylinder(path, t, radius, height, axis, mat=None, collider=False):
    g = UsdGeom.Cylinder.Define(stage, path)
    g.CreateRadiusAttr(radius)
    g.CreateHeightAttr(height)
    g.CreateAxisAttr(axis)
    fix_extent(g)
    xform_ops(g.GetPrim(), t=t)
    if mat: bind(g.GetPrim(), mat)
    if collider: collide(g.GetPrim())
    return g.GetPrim()


def capsule(path, t, radius, height, axis, mat=None):
    g = UsdGeom.Capsule.Define(stage, path)
    g.CreateRadiusAttr(radius)
    g.CreateHeightAttr(height)
    g.CreateAxisAttr(axis)
    fix_extent(g)
    xform_ops(g.GetPrim(), t=t)
    if mat: bind(g.GetPrim(), mat)
    return g.GetPrim()


def cone(path, t, radius, height, axis, mat=None):
    g = UsdGeom.Cone.Define(stage, path)
    g.CreateRadiusAttr(radius)
    g.CreateHeightAttr(height)
    g.CreateAxisAttr(axis)
    fix_extent(g)
    xform_ops(g.GetPrim(), t=t)
    if mat: bind(g.GetPrim(), mat)
    return g.GetPrim()

# ------------------------------------------------------------------
# 재질
# ------------------------------------------------------------------
M_GRAPHITE = visual_mat("graphite", (0.10, 0.11, 0.13), rough=0.55)
M_YELLOW   = visual_mat("yellow",   (1.00, 0.76, 0.10), rough=0.35)
M_RUBBER   = visual_mat("rubber",   (0.02, 0.02, 0.02), rough=0.90)
M_CARGO    = visual_mat("cargo",    (0.92, 0.92, 0.90), rough=0.50)
M_METAL    = visual_mat("metal",    (0.62, 0.64, 0.68), rough=0.30, metal=0.8)
M_GLASS    = visual_mat("glass",    (0.02, 0.05, 0.10), rough=0.05)
M_PANEL    = visual_mat("panel",    (0.04, 0.04, 0.05), rough=0.40)
M_HEADLT   = visual_mat("headlight",(1.00, 0.97, 0.85), rough=0.20, emissive=(1.0, 0.95, 0.8))
M_DUCK     = visual_mat("duck",     (1.00, 0.88, 0.20), rough=0.40)
M_BEAK     = visual_mat("beak",     (1.00, 0.45, 0.05), rough=0.40)
# LED: 기본은 은은하게(dim). LED 서비스에서 emissiveColor 를 바꿔 켜고 끈다.
M_LED_R = visual_mat("led_red",   (0.90, 0.05, 0.05), rough=0.2, emissive=(0.15, 0.0, 0.0))
M_LED_G = visual_mat("led_green", (0.05, 0.90, 0.10), rough=0.2, emissive=(0.0, 0.15, 0.0))
M_LED_B = visual_mat("led_blue",  (0.05, 0.25, 0.95), rough=0.2, emissive=(0.0, 0.0, 0.15))

PM_WHEEL  = physics_mat("wheel_mat",  1.2, 1.0, 0.0, "max")
PM_CASTER = physics_mat("caster_mat", 0.0, 0.0, 0.0, "min")

# ------------------------------------------------------------------
# 루트 + chassis (강체)
# ------------------------------------------------------------------
root = UsdGeom.Xform.Define(stage, ROOT).GetPrim()
xform_ops(root, t=START_POS)
UsdPhysics.ArticulationRootAPI.Apply(root)

chassis = UsdGeom.Xform.Define(stage, CH).GetPrim()
xform_ops(chassis, t=(0, 0, CHASSIS_Z))
UsdPhysics.RigidBodyAPI.Apply(chassis)
UsdPhysics.MassAPI.Apply(chassis).CreateMassAttr(CHASSIS_MASS)

# --- 충돌 있는 부품 (기능) ---
cube(CH + "/body", (0, 0, 0), (0.18, 0.14, 0.06), M_GRAPHITE, collider=True)

# 적재함: 내부 0.10 x 0.10 x 0.04, 벽 두께 0.005
cube(CH + "/cargo_floor",      (-0.03, 0, 0.0325),      (0.11, 0.11, 0.005), M_CARGO, collider=True)
cube(CH + "/cargo_wall_front", (0.0225, 0, 0.055),      (0.005, 0.11, 0.04), M_CARGO, collider=True)
cube(CH + "/cargo_wall_back",  (-0.0825, 0, 0.055),     (0.005, 0.11, 0.04), M_CARGO, collider=True)
cube(CH + "/cargo_wall_left",  (-0.03, 0.0525, 0.055),  (0.11, 0.005, 0.04), M_CARGO, collider=True)
cube(CH + "/cargo_wall_right", (-0.03, -0.0525, 0.055), (0.11, 0.005, 0.04), M_CARGO, collider=True)

# 보조바퀴 (마찰 0)
caster = sphere(CH + "/caster", (-0.07, 0, -0.04), 0.015, M_METAL, collider=True)
bind_physics(caster, PM_CASTER)

# --- 보기용 부품 (충돌 없음) ---
cube(CH + "/deco_deck", (0, 0, 0.032), (0.184, 0.144, 0.004), M_YELLOW)
capsule(CH + "/deco_bumper_front", (0.097, 0, -0.012), 0.010, 0.10, "Y", M_RUBBER)
capsule(CH + "/deco_bumper_rear", (-0.097, 0, -0.012), 0.010, 0.10, "Y", M_RUBBER)
for side, y in (("left", HALF_L), ("right", -HALF_L)):
    cube(CH + f"/deco_fender_{side}", (WHEEL_X, y, 0.0135), (0.075, 0.03, 0.004), M_YELLOW)
sphere(CH + "/deco_headlight_left",  (0.088, 0.045, 0.005), 0.006, M_HEADLT)
sphere(CH + "/deco_headlight_right", (0.088, -0.045, 0.005), 0.006, M_HEADLT)

# LED 패널 + LED 3개
cube(CH + "/deco_led_panel", (0.045, 0, 0.036), (0.02, 0.075, 0.004), M_PANEL)
cube(CH + "/led_r", (0.045, 0.025, 0.044),  (0.012, 0.012, 0.012), M_LED_R)
cube(CH + "/led_g", (0.045, 0.0, 0.044),    (0.012, 0.012, 0.012), M_LED_G)
cube(CH + "/led_b", (0.045, -0.025, 0.044), (0.012, 0.012, 0.012), M_LED_B)

# 카메라 마스트 + 하우징 + 렌즈 (모두 카메라 뒤쪽이라 시야를 가리지 않음)
cylinder(CH + "/deco_cam_mast", (0.074, 0, 0.0425), 0.004, 0.017, "Z", M_METAL)
cube(CH + "/deco_cam_housing", (0.074, 0, 0.065), (0.02, 0.045, 0.028), M_PANEL)
cylinder(CH + "/deco_cam_lens", (0.0865, 0, 0.065), 0.0075, 0.005, "X", M_GLASS)

# 오리 마스코트 (하우징 위)
sphere(CH + "/deco_duck_body", (0.073, 0, 0.0875), 0.0085, M_DUCK)
sphere(CH + "/deco_duck_head", (0.079, 0, 0.0985), 0.0058, M_DUCK)
cone(CH + "/deco_duck_beak", (0.087, 0, 0.0975), 0.0035, 0.007, "X", M_BEAK)

# 전방 카메라: 앞(+X)을 보고 아래로 30도
cam = UsdGeom.Camera.Define(stage, CH + "/front_camera")
cam.CreateFocalLengthAttr(18.0)
cam.CreateHorizontalApertureAttr(20.955)
cam.CreateVerticalApertureAttr(15.716)          # 4:3 (640x480)
cam.CreateClippingRangeAttr(Gf.Vec2f(0.01, 100.0))  # 기본 near=1m 이면 바닥이 잘려 안 보임
xform_ops(cam.GetPrim(), t=(0.09, 0, 0.065), r=(60, 0, -90))

# ------------------------------------------------------------------
# 바퀴 (각각 강체) + 관절
# ------------------------------------------------------------------
for side, y in (("left", HALF_L), ("right", -HALF_L)):
    wpath = f"{ROOT}/wheel_{side}"
    wheel = cylinder(wpath, (WHEEL_X, y, WHEEL_R), WHEEL_R, WHEEL_W, "Y", M_RUBBER, collider=True)
    UsdPhysics.RigidBodyAPI.Apply(wheel)
    UsdPhysics.MassAPI.Apply(wheel).CreateMassAttr(WHEEL_MASS)
    bind_physics(wheel, PM_WHEEL)

    # 보기용 허브 + 회전 확인용 막대
    cylinder(wpath + "/deco_hub", (0, 0, 0), 0.017, WHEEL_W + 0.0002, "Y", M_YELLOW)
    cube(wpath + "/deco_spoke", (0, 0, 0), (0.03, WHEEL_W + 0.0006, 0.004), M_GRAPHITE)

    j = UsdPhysics.RevoluteJoint.Define(stage, f"{ROOT}/joint_wheel_{side}")
    j.CreateBody0Rel().SetTargets([Sdf.Path(CH)])
    j.CreateBody1Rel().SetTargets([Sdf.Path(wpath)])
    j.CreateAxisAttr("Y")
    j.CreateLocalPos0Attr(Gf.Vec3f(WHEEL_X, y, WHEEL_R - CHASSIS_Z))
    j.CreateLocalRot0Attr(Gf.Quatf(1, 0, 0, 0))
    j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0))
    j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))

    drive = UsdPhysics.DriveAPI.Apply(j.GetPrim(), "angular")
    drive.CreateTypeAttr("force")
    drive.CreateStiffnessAttr(DRIVE_STIFFNESS)
    drive.CreateDampingAttr(DRIVE_DAMPING)
    drive.CreateMaxForceAttr(DRIVE_MAX_FORCE)
    drive.CreateTargetVelocityAttr(0.0)

print("=" * 60)
print("[완료] Duckiebot 생성:", ROOT)
print("  관절: joint_wheel_left, joint_wheel_right (Axis Y)")
print("  카메라:", CH + "/front_camera")
print("  LED 재질:", LOOKS + "/duckie_led_red | _green | _blue")
print("  다음: 카메라 시점 확인 -> Target Velocity 200 주행 테스트 -> Ctrl+S")
print("=" * 60)
