# 2026 로보틱스 기말 프로젝트 — Isaac Sim 통합 물류 + 실물 SO-101 ACT

> Isaac Sim에서 Duckiebot이 검은 라인을 영상처리로 따라가 정지선에 멈추면 SO-101이 경로점으로 큐브를 싣고, 실물 SO-101은 시연 데이터로 ACT 정책을 학습해 큐브를 상자에 옮긴다.

- 1분 시연 영상: (링크)
- 데이터셋 · ACT 모델: (링크)

## 1. 시스템 구성

- 시뮬레이션 PC: (OS) / Isaac Sim (버전) / ROS 2 Humble (WSL Ubuntu 22.04) / GPU (모델)
- 실물 장비: SO-101 leader · follower, Jetson (모델), 손목 카메라 1대 (해상도, 25 fps)

## 2. 인터페이스 표

| 이름 | 종류 · 형식 | 보내는 쪽 | 받는 쪽 | 단위 · 의미 |
| --- | --- | --- | --- | --- |
| `/duckie/cmd_vel` | 토픽 · `geometry_msgs/Twist` | line_follower | duckie_driver | linear.x = v [m/s], angular.z = ω [rad/s], 양수면 좌회전 |
| `/duckie/wheel_left_cmd` | 토픽 · `std_msgs/Float64` | duckie_driver | Isaac Sim | 왼쪽 바퀴 각속도 [rad/s] = (v − L·ω/2)/r |
| `/duckie/wheel_right_cmd` | 토픽 · `std_msgs/Float64` | duckie_driver | Isaac Sim | 오른쪽 바퀴 각속도 [rad/s] = (v + L·ω/2)/r |
| `/duckie/camera/image_raw` | 토픽 · `sensor_msgs/Image` | Isaac Sim | line_follower | 전방 카메라 영상 |
| `/duckie_led_control` | 서비스 · `logistics_interfaces/srv/LedControl` | duckie_led_server | mission_manager | red / green / blue |
| `/duckie/led_rgb` | 토픽 · `std_msgs/ColorRGBA` | duckie_led_server | Isaac Sim | LED 색 (0~1) |
| `/so101/joint_states` | 토픽 · `sensor_msgs/JointState` | Isaac Sim | so101_waypoint, leader_teleop | 관절 6개 현재각 [rad] |
| `/so101/joint_command` | 토픽 · `sensor_msgs/JointState` | so101_waypoint 또는 leader_teleop (동시에 하나만) | Isaac Sim | 관절 6개 목표각 [rad] |
| `/mission/arrived` | 토픽 · `std_msgs/Bool` | line_follower | mission_manager | 도킹 허용 범위 안에 정지함 |
| `/mission/start_load` | 토픽 · `std_msgs/Bool` | mission_manager | so101_waypoint | 경로점 적재 시작 |
| `/mission/loaded` | 토픽 · `std_msgs/Bool` | so101_waypoint | mission_manager | 경로점 실행이 끝남 |
| `/mission/failed` | 토픽 · `std_msgs/String` | line_follower, so101_waypoint | mission_manager | 실패 이유 |

관절 순서: shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper (단위 rad)

**미션 신호 중복 수신 · 재실행 방지:** (mission_manager가 상태 변수를 검사해, 주행 상태에서만 `/mission/arrived`를, LOADING 상태에서만 `/mission/loaded`를 한 번 받고 나머지는 무시하는 방법을 적는다)

## 3. 디렉터리 구조

```text
.
├── usd/                    # Isaac Sim 장면 (scene_partA.usd, scene_partB.usd, scene_integrated.usd)
├── ros2_ws/src/
│   ├── logistics_interfaces/   # LedControl.srv
│   └── logistics_pkg/          # 노드 6개, launch
├── lerobot/                # 보정 · 녹화 · 학습 · 실행 명령과 설정
└── docs/                   # 그림, 시험 기록, 로그
```

## 4. Isaac Sim 장면 준비

- 모델 파일 위치: (Duckiebot, SO-101 URDF/USD)
- 장면 열기와 실행: (순서)

## 5. Part A: Duckiebot 실행

```bash
# 노드 실행 명령
# LED 서비스 · 모터 제어 테스트 명령
```

## 6. Part B-1: SO-101 시뮬레이션 실행

```bash
# 경로점 모드
# leader arm 원격조작 모드 (경로점 모드와 동시 실행 금지)
```

- 모드 전환 방법: (적는다)

## 7. Part B-2: 실물 SO-101 ACT

- 보정 · 녹화 · 학습(Colab) · 실행 명령과 설정: (적는다)
- 데이터셋 요약: 유효 에피소드 (N)개, 위치별 (P1~P5 각 N개)
- 데이터셋 · 모델 다운로드: (링크)

## 8. 통합 미션 실행

```bash
# 1) Isaac Sim에서 usd/scene_integrated.usd를 열고 Play
# 2) 이후 사람 개입 없음
ros2 launch logistics_pkg integrated_mission.launch.py
```

## 9. 시험 방법

| 시험 ID | 초기 조건 | 기대 동작 |
| --- | --- | --- |
| R1-01~R1-04 | Duckiebot 정지 | LED 3색 / 좌우 바퀴 독립 / 전진·회전·정지 / 영상 수신 |
| A-01~A-03 | 출발 S1~S3 | 라인 추종 후 도킹 범위 안에 정지 |
| A-04 | 출발 S4 (라인이 안 보임) | 전진하지 않고 회전 탐색 |
| B-01~B-03 | SO-101 홈 자세, 큐브 고정 위치 | 경로점으로 적재, 그리퍼를 연 뒤에도 그대로 |
| T-01 | leader arm 연결 | 관절 6개가 실물과 같은 방향으로 움직임 |
| I-01~I-03 | 출발 S1~S3 | 1~5단계 자동 진행, LED blue로 끝남 |
| I-04 | 적재 중 so101_waypoint 종료 | 60초 뒤 STOP |

- ACT 평가: 학습 위치 P1~P5 각 1회 + 새 위치 N1 3회, N2 2회 = 10회, 시도당 제한 시간 30초

## 10. 팀원 및 역할

| 팀원 | 담당 | 기여도 |
| --- | --- | --- |
| 팀원 1 | Isaac Sim 장면 · 물리 설정 · 통합 실행 시험 · 시험 기록표 | 25% |
| 팀원 2 | ROS 2 노드 6종 · LED 서비스 형식 · launch · 원격조작 연결 | 25% |
| 팀원 3 | 실물 SO-101 보정 · 시연 녹화 · ACT 학습 · 10회 평가 | 25% |
| 팀원 4 | README · 최종 보고서 · 발표자료 · 1분 영상 · AI 활용 기록 | 25% |
