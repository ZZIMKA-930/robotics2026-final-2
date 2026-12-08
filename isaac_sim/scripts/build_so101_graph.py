# build_so101_graph.py  (Isaac Sim Script Editor 에서 실행, 반드시 Stop 상태에서)
#
# SO-101 용 ROS 2 Action Graph 를 /World/SO101_Graph 에 새로 만든다.
#   발행: /so101/joint_states   (sensor_msgs/JointState, 현재 관절 각도)
#   구독: /so101/joint_command  (sensor_msgs/JointState, 목표 관절 각도) -> Articulation Controller
# 기존 더키봇 그래프(/World/ActionGraph)는 건드리지 않는다.

import omni.graph.core as og
import omni.usd
from pxr import Sdf, UsdPhysics

GRAPH_PATH = "/World/SO101_Graph"
ROBOT_TOP = "/World/so101_new_calib"
TOPIC_STATE = "/so101/joint_states"
TOPIC_CMD = "/so101/joint_command"

stage = omni.usd.get_context().get_stage()

# 1) 로봇의 Articulation Root 찾기
robot = stage.GetPrimAtPath(ROBOT_TOP)
if not robot.IsValid():
    raise RuntimeError(f"{ROBOT_TOP} 없음 - Stage 에서 로봇 이름을 확인해 줘")
from pxr import Usd
art_root = None
for p in Usd.PrimRange(robot):
    if p.HasAPI(UsdPhysics.ArticulationRootAPI):
        art_root = p.GetPath().pathString
        break
if art_root is None:
    art_root = ROBOT_TOP
print("[SO101] articulation root =", art_root)

# 2) 이 Isaac 버전에 등록된 노드 타입 이름 찾기 (버전마다 앞부분이 달라서 자동 검색)
all_types = og.get_registered_nodes()
def find_type(suffix):
    hits = [t for t in all_types if t.endswith("." + suffix)]
    if not hits:
        ros_like = sorted(t for t in all_types if "ROS2" in t or "Articulation" in t)
        print("[SO101] 후보 목록:", ros_like)
        raise RuntimeError(f"노드 타입 '{suffix}' 를 못 찾음")
    hits.sort(key=lambda t: (0 if t.startswith("isaacsim") else 1, len(t)))
    return hits[0]

T_TICK = find_type("OnPlaybackTick")
T_CTX = find_type("ROS2Context")
T_TIME = find_type("IsaacReadSimulationTime")
T_PUB = find_type("ROS2PublishJointState")
T_SUB = find_type("ROS2SubscribeJointState")
T_CTRL = find_type("IsaacArticulationController")
for n, t in [("tick", T_TICK), ("ctx", T_CTX), ("time", T_TIME), ("pub", T_PUB), ("sub", T_SUB), ("ctrl", T_CTRL)]:
    print(f"[SO101] {n:5s} -> {t}")

# 3) 같은 이름 그래프가 있으면 지우고 새로 만들기
if stage.GetPrimAtPath(GRAPH_PATH).IsValid():
    stage.RemovePrim(GRAPH_PATH)

keys = og.Controller.Keys
og.Controller.edit(
    {"graph_path": GRAPH_PATH, "evaluator_name": "execution"},
    {
        keys.CREATE_NODES: [
            ("Tick", T_TICK),
            ("Context", T_CTX),
            ("SimTime", T_TIME),
            ("PubJointState", T_PUB),
            ("SubJointCmd", T_SUB),
            ("ArtController", T_CTRL),
        ],
        keys.CONNECT: [
            ("Tick.outputs:tick", "PubJointState.inputs:execIn"),
            ("Tick.outputs:tick", "SubJointCmd.inputs:execIn"),
            ("Tick.outputs:tick", "ArtController.inputs:execIn"),
            ("Context.outputs:context", "PubJointState.inputs:context"),
            ("Context.outputs:context", "SubJointCmd.inputs:context"),
            ("SimTime.outputs:simulationTime", "PubJointState.inputs:timeStamp"),
            ("SubJointCmd.outputs:jointNames", "ArtController.inputs:jointNames"),
            ("SubJointCmd.outputs:positionCommand", "ArtController.inputs:positionCommand"),
            ("SubJointCmd.outputs:velocityCommand", "ArtController.inputs:velocityCommand"),
            ("SubJointCmd.outputs:effortCommand", "ArtController.inputs:effortCommand"),
        ],
        keys.SET_VALUES: [
            ("PubJointState.inputs:topicName", TOPIC_STATE),
            ("SubJointCmd.inputs:topicName", TOPIC_CMD),
        ],
    },
)

# 4) targetPrim(로봇 지정) 은 USD 관계로 직접 설정 (버전 차이 없이 확실하게)
for node in ["PubJointState", "ArtController"]:
    prim = stage.GetPrimAtPath(f"{GRAPH_PATH}/{node}")
    rel = prim.GetRelationship("inputs:targetPrim")
    if not rel:
        rel = prim.CreateRelationship("inputs:targetPrim", custom=True)
    rel.SetTargets([Sdf.Path(art_root)])
    print(f"[SO101] {node}.targetPrim = {rel.GetTargets()}")

print("[SO101] 완료: Stop 상태에서 File > Save 후 Play 하고 ros2 topic list 로 확인")
