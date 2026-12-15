# Isaac Sim 장면 및 로봇 모델 (`usd/`)

본 디렉터리에는 Isaac Sim 6.2.0에서 작성한 통합 물류 미션 장면(`scene_partA_1.usd`) 및 로봇 모델(Duckiebot, SO-101 URDF/USD)을 배치한다.

## 1. 파일 배치

- `scene_partA_1.usd`: Duckiebot, SO-101, 주행 트랙(검은 라인·빨간 정지선), 적재 구역, 빨간 큐브, ROS 2 Bridge Action Graph가 모두 포함된 통합 장면 파일
- `so101_new_calib/`: 장면이 상대 경로(`./so101_new_calib/so101_new_calib.usda`)로 참조하는 SO-101 모델 (`TheRobotStudio/SO-ARM100`의 SO-101 URDF를 Isaac Sim URDF USD Converter로 변환, 물리 variant `physx` 사용). 폴더 전체가 장면 파일과 같은 위치에 있어야 SO-101이 함께 열린다.

```text
usd/
├── scene_partA_1.usd
└── so101_new_calib/
    ├── so101_new_calib.usda
    └── payloads/
        ├── base.usda, robot.usda, instances.usda, materials.usda
        ├── geometries.usd          # 링크 메시 (약 5.8 MB)
        └── Physics/
            ├── physics.usda        # 질량·관성, 관절 축·제한
            ├── physx.usda
            └── mujoco.usda
```

- Duckiebot, 라인·정지선, 큐브, 재질, ROS 2 Bridge Action Graph는 `scene_partA_1.usd` 안에 직접 들어 있다. 재질 `OmniPBR.mdl`은 Isaac Sim 기본 제공 재질이다.

## 2. 주요 물리 · ROS 2 Bridge 설정 요약

- **ROS 2 Domain ID:** `ROS_DOMAIN_ID=0`
- **Duckiebot:**
  - 바퀴 반경 `r = 0.0325 m`, 윤거 `L = 0.17 m`
  - 구동 관절: `joint_wheel_left`, `joint_wheel_right` (`/duckie/wheel_cmd` 구독)
  - 전방 카메라: 바닥 라인이 보이도록 하향 장착, 640×480 (`/duckie/camera/image_raw` 발행)
  - 상태 LED: `/duckie/led_state` 문자열(`red` | `green` | `blue` | `off`) 구독
- **SO-101 (6관절 Articulation):**
  - 관절 순서: `shoulder_pan`, `shoulder_lift`, `elbow_flex`, `wrist_flex`, `wrist_roll`, `gripper`
  - 토픽: `/so101/joint_states` (발행), `/so101/joint_command` (구독)
  - 바닥 라인 및 정지선 평면은 바퀴 걸림 방지를 위해 Collision 비활성화

## 3. 실행 순서

1. `ROS_DOMAIN_ID=0` 환경에서 Isaac Sim 실행 (장면 작성·시험: 6.2.0, 학교 실습실 PC: 5.1.0. 5.1.0에서는 Play 후 `ros2 topic list`로 Bridge 토픽 4개가 모두 나오는지 확인)
2. `usd/scene_partA_1.usd` 열기 후 **Play** 클릭
3. ROS 2 터미널에서 통합 미션 실행:
   ```bash
   ros2 launch logistics_pkg integrated_mission.launch.py
   ```
