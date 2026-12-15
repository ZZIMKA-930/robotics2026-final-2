# Isaac Sim 장면 및 로봇 모델 (`usd/`)

본 디렉터리에는 Isaac Sim 5.1.0 통합 물류 미션 장면(`scene_integrated.usd`) 및 로봇 모델(Duckiebot, SO-101 URDF/USD)을 배치한다.

## 1. 파일 배치

- `scene_integrated.usd`: Duckiebot, SO-101, 주행 트랙(검은 라인·빨간 정지선), 적재 구역, 빨간 큐브, ROS 2 Bridge Action Graph가 모두 포함된 통합 장면 파일
- `assets/` (선택): Duckiebot 및 SO-101 개별 URDF/USD 파일 (`TheRobotStudio/SO-ARM100` 기반 SO-101 임포트)

> **대용량 파일 안내:** GitHub 단일 파일 제한(100 MB)으로 인해 `.usd` 원본 파일이 직접 업로드되지 않은 경우, 아래 Google Drive 링크에서 다운로드하여 이 폴더(`usd/`)에 배치하십시오.
> - Google Drive 링크: `[여기에_USD_Google_Drive_링크_입력]`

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

1. `ROS_DOMAIN_ID=0` 환경에서 Isaac Sim 5.1.0 실행
2. `usd/scene_integrated.usd` 열기 후 **Play** 클릭
3. ROS 2 터미널에서 통합 미션 실행:
   ```bash
   ros2 launch logistics_pkg integrated_mission.launch.py
   ```
