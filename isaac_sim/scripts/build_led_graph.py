# build_led_graph.py  (Isaac Sim Script Editor 에서 실행, 반드시 Stop 상태에서)
#
# /duckie/led_state (std_msgs/String: "red" / "green" / "blue" / "off") 를 받아서
# 더키봇 LED(led_r / led_g / led_b) 중 해당 색을 밝게 켜고 나머지는 은은하게(dim) 만든다.
# 그래프는 장면에 저장되므로 학교 PC 에서도 그대로 동작한다.
# 기존 그래프(/World/ActionGraph, /World/SO101_Graph)는 건드리지 않는다.

import carb
import omni.kit.app
import omni.graph.core as og
import omni.usd

GRAPH_PATH = "/World/LED_Graph"
TOPIC = "/duckie/led_state"

# 0) Script Node 확장 켜기 + 실행 허용
carb.settings.get_settings().set("/app/omni.graph.scriptnode/opt_in", True)
carb.settings.get_settings().set("/app/omni.graph.scriptnode/enable_opt_in", False)
omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("omni.graph.scriptnode", True)

stage = omni.usd.get_context().get_stage()
for c in ["red", "green", "blue"]:
    p = f"/World/Looks/duckie_led_{c}/Shader"
    if not stage.GetPrimAtPath(p).IsValid():
        raise RuntimeError(f"{p} 없음 - LED 재질 경로를 확인해 줘")

all_types = og.get_registered_nodes()
def find_type(suffix):
    hits = [t for t in all_types if t.endswith("." + suffix)]
    if not hits:
        print("[LED] 후보 목록:", sorted(t for t in all_types if "ROS2" in t or "Script" in t))
        raise RuntimeError(f"노드 타입 '{suffix}' 를 못 찾음")
    hits.sort(key=lambda t: (0 if t.startswith("isaacsim") or t.startswith("omni.graph") else 1, len(t)))
    return hits[0]

T_TICK = find_type("OnPlaybackTick")
T_CTX = find_type("ROS2Context")
T_SUB = find_type("ROS2Subscriber")
T_SCRIPT = find_type("ScriptNode")
for n, t in [("tick", T_TICK), ("ctx", T_CTX), ("sub", T_SUB), ("script", T_SCRIPT)]:
    print(f"[LED] {n:6s} -> {t}")

# Script Node 안에서 돌아갈 코드: 메시지가 올 때마다 LED 재질의 emissiveColor 변경
SCRIPT = '''
import omni.usd
import omni.graph.core as og
from pxr import Gf

GRAPH_PATH = "/World/LED_Graph"
# 켜짐: 원래 색 + 강한 발광 / 꺼짐: 어두운 색 + 발광 없음
ON_DIFF = {"red": (0.90, 0.05, 0.05), "green": (0.05, 0.90, 0.10), "blue": (0.05, 0.25, 0.95)}
ON_EMIS = {"red": (10.0, 0.0, 0.0), "green": (0.0, 10.0, 0.0), "blue": (0.0, 0.0, 10.0)}
OFF_DIFF = {"red": (0.12, 0.03, 0.03), "green": (0.03, 0.12, 0.04), "blue": (0.03, 0.05, 0.12)}
OFF_EMIS = (0.0, 0.0, 0.0)

def _apply(color):
    stage = omni.usd.get_context().get_stage()
    for c in ("red", "green", "blue"):
        sh = stage.GetPrimAtPath(f"/World/Looks/duckie_led_{c}/Shader")
        on = (c == color)
        sh.GetAttribute("inputs:diffuseColor").Set(Gf.Vec3f(*(ON_DIFF[c] if on else OFF_DIFF[c])))
        sh.GetAttribute("inputs:emissiveColor").Set(Gf.Vec3f(*(ON_EMIS[c] if on else OFF_EMIS)))

def setup(db):
    _apply("off")

def compute(db):
    try:
        msg = og.Controller.get(og.Controller.attribute(GRAPH_PATH + "/SubLed.outputs:data"))
    except Exception as e:
        db.log_warning(f"LED: outputs:data 읽기 실패 {e}")
        return True
    color = str(msg).strip().lower()
    if color in ("false", "none", ""):
        color = "off"   # ros2 topic pub 에서 off 가 YAML false 로 바뀌는 경우
    if color in ("red", "green", "blue", "off"):
        _apply(color)
    else:
        db.log_warning(f"LED: 알 수 없는 색 '{color}'")
    return True

def cleanup(db):
    _apply("off")
'''

if stage.GetPrimAtPath(GRAPH_PATH).IsValid():
    stage.RemovePrim(GRAPH_PATH)

keys = og.Controller.Keys
og.Controller.edit(
    {"graph_path": GRAPH_PATH, "evaluator_name": "execution"},
    {
        keys.CREATE_NODES: [
            ("Tick", T_TICK),
            ("Context", T_CTX),
            ("SubLed", T_SUB),
            ("LedScript", T_SCRIPT),
        ],
        keys.SET_VALUES: [
            ("SubLed.inputs:messagePackage", "std_msgs"),
            ("SubLed.inputs:messageSubfolder", "msg"),
            ("SubLed.inputs:messageName", "String"),
            ("SubLed.inputs:topicName", TOPIC),
            ("LedScript.inputs:script", SCRIPT),
        ],
        keys.CONNECT: [
            ("Tick.outputs:tick", "SubLed.inputs:execIn"),
            ("Context.outputs:context", "SubLed.inputs:context"),
            ("SubLed.outputs:execOut", "LedScript.inputs:execIn"),
        ],
    },
)

# 지금 LED 를 모두 꺼진 상태로 초기화
from pxr import Gf
_off = {"red": (0.12, 0.03, 0.03), "green": (0.03, 0.12, 0.04), "blue": (0.03, 0.05, 0.12)}
for c, v in _off.items():
    sh = stage.GetPrimAtPath(f"/World/Looks/duckie_led_{c}/Shader")
    sh.GetAttribute("inputs:diffuseColor").Set(Gf.Vec3f(*v))
    sh.GetAttribute("inputs:emissiveColor").Set(Gf.Vec3f(0, 0, 0))

print("[LED] 완료: Stop 상태에서 Ctrl+S 저장 -> Play -> ros2 topic pub 로 시험")
