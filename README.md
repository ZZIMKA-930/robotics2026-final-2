# 2026 로보틱스 기말 프로젝트 — Isaac Sim 통합 물류 + 실물 SO-101 ACT

> Isaac Sim에서 Duckiebot이 검은 라인을 영상처리로 따라가 정지선에 멈추면 SO-101이 경로점으로 큐브를 싣고, 실물 SO-101은 시연 데이터로 ACT 정책을 학습해 큐브를 상자에 옮긴다.

- 1분 시연 영상: (링크)
- 데이터셋 · ACT 모델: (링크)

## 1. 시스템 구성

- 시뮬레이션 PC: (OS) / Isaac Sim 5.1.0 (Full) / ROS 2 Humble (WSL Ubuntu 22.04) / GPU (모델) / `ROS_DOMAIN_ID=0`
- 실물 장비: SO-101 leader · follower, Jetson (모델), 손목 카메라 1대 (640×480, 25 fps)

## 2. 인터페이스 표 (인수인계서 v2 확정 규격)

| 이름 | 종류 · 형식 | 보내는 쪽 | 받는 쪽 | 단위 · 의미 |
| --- | --- | --- | --- | --- |
| `/duckie/cmd_vel` | 토픽 · `geometry_msgs/Twist` | line_follower | duckie_driver | `linear.x = v` [m/s], `angular.z = ω` [rad/s], 양수면 좌회전 |
| `/duckie/wheel_cmd` | 토픽 · `sensor_msgs/JointState` | duckie_driver | Isaac Sim | `name: ["joint_wheel_left", "joint_wheel_right"]`, `velocity: [ω_L, ω_R]` [rad/s] (`r=0.0325m`, `L=0.17m`, 어댑터 없이 직접 수신) |
| `/duckie/camera/image_raw` | 토픽 · `sensor_msgs/Image` | Isaac Sim | line_follower | 전방 카메라 영상 (640×480) |
| `/duckie_led_control` | 서비스 · `duckie_interfaces/srv/SetLed` | mission_manager | duckie_led_server | 요청 `color`: `"red"` \| `"green"` \| `"blue"` \| `"off"` |
| `/duckie/led_state` | 토픽 · `std_msgs/String` | duckie_led_server | Isaac Sim | LED 상태 문자열 (`red` \| `green` \| `blue` \| `off`) |
| `/so101/joint_states` | 토픽 · `sensor_msgs/JointState` | Isaac Sim | so101_waypoint, leader_teleop | 관절 6개 현재각 [rad] |
| `/so101/joint_command` | 토픽 · `sensor_msgs/JointState` | so101_waypoint 또는 leader_teleop (단독 1개만) | Isaac Sim | 관절 6개 목표각 [rad] |
| `/mission/arrived` | 토픽 · `std_msgs/Bool` | line_follower | mission_manager | 빨간 정지선 도킹 허용 범위 안 정지 시 `true` 1회 발행 |
| `/mission/load_start` | 토픽 · `std_msgs/Bool` | mission_manager | so101_waypoint | 경로점 적재 시작 (`true`) |
| `/mission/loaded` | 토픽 · `std_msgs/Bool` | so101_waypoint | mission_manager | 9단계 경로점 적재 완료 시 `true` 발행 |
| `/mission/failed` | 토픽 · `std_msgs/String` | line_follower | mission_manager | 실패 사유 (예: `line_search_timeout`) |

- SO-101 관절 순서: `shoulder_pan`, `shoulder_lift`, `elbow_flex`, `wrist_flex`, `wrist_roll`, `gripper` (단위 `rad`, 그리퍼 `1.0`=열림 / `0.0`=닫힘)

**미션 신호 중복 수신 · 재실행 방지:**
- `line_follower`: 도킹 시 `self.arrived = True`로 `/mission/arrived`를 1회만 발행 후 정지한다.
- `mission_manager`: 상태 머신(`FOLLOW` → `ARRIVED` → `LOADING` → `DONE`/`STOP`)을 검사해 해당 상태가 아닌 중복 신호는 `[ignored]` 로그만 남기고 무시한다.
- `so101_waypoint` / `leader_teleop`: 실행 중·완료 후(`is_running`, `is_done`) 중복 `/mission/load_start`를 차단하고, `/so101/joint_command` 발행자 충돌 시 `leader_teleop`을 즉시 종료한다.

## 3. 디렉터리 구조

```text
.
├── duckie_interfaces/          # 커스텀 서비스 정의 (srv/SetLed.srv)
├── logistics_pkg/              # ROS 2 제어·비전·미션·원격조작 패키지
│   ├── config/so101_waypoints.json
│   ├── launch/integrated_mission.launch.py
│   └── logistics_pkg/          # 노드 6종 (driver, led, line, waypoint, manager, teleop)
└── README.md
```

## 4. Isaac Sim 장면 준비

- 모델 파일 위치: (Duckiebot, SO-101 URDF/USD)
- 장면 열기와 실행: (순서)

## 5. Part A: Duckiebot 실행

```bash
cd ~/ros2_ws && colcon build --symlink-install && source install/setup.bash
ros2 run logistics_pkg duckie_driver
ros2 run logistics_pkg duckie_led_server
ros2 run logistics_pkg line_follower
ros2 service call /duckie_led_control duckie_interfaces/srv/SetLed "{color: 'green'}"
ros2 topic pub --once /duckie/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}, angular: {z: 0.0}}"
```

### 영상처리 최종 파라미터 (`line_follower.py`, 640×480)

| 구분 | 파라미터 / 항목 | 적용 값 | 비고 |
| --- | --- | --- | --- |
| ROI | 라인 추종 영역 | `y = 0.60h ~ h` (288~479px) | 하단 40% |
| 라인 검출 | 이진화 · 필터 | `GaussianBlur(5x5)` + Otsu | `std<12` 제외, `M[m00]>500`, 빨강 제외 |
| 정지선 | HSV · 최소 픽셀 | H `0~10`/`170~179`, S≥70, V≥50 / `1200` | 분홍 저채도 대응 |
| 도킹 정지 | `stop_top_y` · 하단 | `top_y >= 360` AND `bottom_y >= h-15` | `y ≈ 1.10m` 정지 |
| 주행 제어 | `base`/`slow`/`kp` | `0.12` / `0.04` m/s / `0.0045` | 정지선 감지 시 감속, P 조향 |
| 이탈 복구 | `search_omega`/`timeout` | `0.45` rad/s / `10.0` s | `last_err` 방향 제자리 회전 재탐색 후 `/mission/failed` 정지 |

## 6. Part B-1: SO-101 시뮬레이션 실행

```bash
ros2 run logistics_pkg so101_waypoint --ros-args -p mode:=waypoint
# 원격조작 모드 (경로점 모드와 동시 실행 금지)
sudo chmod 666 /dev/ttyACM0
ros2 run logistics_pkg leader_teleop --ros-args -p mode:=teleop -p port:=/dev/ttyACM0
```

- **모드 전환 방법:** `so101_waypoint`와 `leader_teleop`은 모두 `/so101/joint_command`를 발행하므로 동시 실행하지 않으며, `integrated_mission.launch.py`에는 `so101_waypoint`만 포함한다.
- **경로점 제어 방식:** `so101_waypoints.json`의 9단계 `sequence`(`q2_down`→`q2_grasp` 분리)를 60Hz 3차 보간(`s = 3t² - 2t³`)으로 발행하며, `then_wait` 대기 중에도 60Hz로 목표 자세를 유지 발행한다.

## 7. Part B-2: 실물 SO-101 ACT

- 보정 · 녹화 · 학습(Colab) · 실행 명령과 설정: (적는다)
- 데이터셋 요약: 유효 에피소드 (N)개, 위치별 (P1~P5 각 N개)
- 데이터셋 · 모델 다운로드: (링크)

## 8. 통합 미션 실행

```bash
# 1) Isaac Sim에서 usd/scene_integrated.usd를 열고 Play (ROS_DOMAIN_ID=0)
# 2) 이후 사람 개입 없음
ros2 launch logistics_pkg integrated_mission.launch.py
```

### 미션 상태 전이도

```text
[시작] (LED: red) -> FOLLOW (v=0.12 / 정지선 감지 시 0.04)
  ├─ 라인 유실(M[m00]<=500) -> `last_err` 방향 제자리 회전 재탐색 (ω=0.45 rad/s)
  │    ├─ 라인 재검출 -> FOLLOW 복귀
  │    └─ 10초 초과(/mission/failed) -> STOP (LED: red)
  └─ 도킹 정지(/mission/arrived) -> ARRIVED (LED: green) -> LOADING (/mission/load_start)
       ├─ 60초 초과 또는 /mission/failed -> STOP (LED: red)
       └─ 적재 완료(/mission/loaded) -> DONE (LED: blue)
```

## 9. 시험 방법

| 시험 ID | 초기 조건 | 기대 동작 |
| --- | --- | --- |
| R1-01~R1-04 | Duckiebot 정지 | LED 3색 / 좌우 바퀴 독립 / 전진·회전·정지 / 영상 수신 |
| A-01~A-03 | 출발 S1~S3 | 라인 추종 후 도킹 범위 안에 정지 |
| A-04 | 출발 S4 (라인 미검출) | 전진하지 않고 회전 탐색 (10초 초과 시 `/mission/failed` 후 정지) |
| B-01~B-03 | SO-101 홈(`q0_ready`), 큐브 고정 | 경로점으로 적재, 그리퍼를 연 뒤에도 그대로 |
| T-01 | leader arm 연결 | 관절 6개가 실물과 같은 방향으로 움직임 |
| I-01~I-03 | 출발 S1~S3 | 1~5단계 자동 진행, LED `blue`로 끝남 |
| I-04 | 적재 중 so101_waypoint 종료 | 60초 뒤 `STOP` (LED `red`) |

- ACT 평가: 학습 위치 P1~P5 각 1회 + 새 위치 N1 3회, N2 2회 = 10회, 시도당 제한 시간 30초

## 10. 팀원 및 역할

| 팀원 | 담당 | 기여도 |
| --- | --- | --- |
| 팀원 1 | Isaac Sim 장면 · 물리 설정 · 통합 실행 시험 · 시험 기록표 | 25% |
| 팀원 2 | ROS 2 노드 6종 · LED 서비스 형식 · launch · 원격조작 연결 | 25% |
| 팀원 3 | 실물 SO-101 보정 · 시연 녹화 · ACT 학습 · 10회 평가 | 25% |
| 팀원 4 | README · 최종 보고서 · 발표자료 · 1분 영상 · AI 활용 기록 | 25% |
