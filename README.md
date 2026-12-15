# 2026 로보틱스 기말 프로젝트 — Isaac Sim 통합 물류 시스템 + 실물 SO-101 ACT 모방학습 (2조)

> Isaac Sim에서 Duckiebot이 검은 라인을 영상처리로 따라가 정지선에 멈추면 SO-101이 경로점으로 큐브를 싣고, 실물 SO-101은 시연 데이터로 ACT 정책을 학습해 큐브를 상자에 옮긴다.

- **1분 시연 영상:** [Google Drive](https://drive.google.com/file/d/1C9qTriJUKl5waGWyFWBElQHUORqt23UE/view?usp=drive_link)
- **데이터셋 · ACT 모델 (Google Drive):** [Google Drive 폴더](https://drive.google.com/drive/folders/1a5R2TDiBtmskQFEpxD5KM9JK8rXOr_l7?usp=sharing)

---

## 1. 시스템 구성

- **시뮬레이션 PC:** Windows 11 / Isaac Sim 6.2.0 (장면 작성·시험) · 5.1.0 (학교 실습실 PC) / ROS 2 Humble (WSL Ubuntu 22.04) / GPU NVIDIA GeForce RTX 5070 / `ROS_DOMAIN_ID=0`
- **실물 장비:** SO-101 Leader · Follower Arm, NVIDIA Jetson Orin NX (Docker 이미지 `ghcr.io/ravediamond/lerobot-jetson:0.7.0-jp6.2`), 손목 카메라 1대 (640×480, 25 fps)
- **ACT 학습 환경:** Google Colab (Tesla T4 GPU)

---

## 2. 인터페이스 표 (확정 규격)

| 이름 | 종류 · 형식 | 보내는 쪽 | 받는 쪽 | 단위 · 의미 |
| --- | --- | --- | --- | --- |
| `/duckie/cmd_vel` | 토픽 · `geometry_msgs/Twist` | `line_follower` | `duckie_driver` | `linear.x = v` [m/s], `angular.z = ω` [rad/s], 양수면 좌회전 |
| `/duckie/wheel_cmd` | 토픽 · `sensor_msgs/JointState` | `duckie_driver` | Isaac Sim | `name: ["joint_wheel_left", "joint_wheel_right"]`, `velocity: [ω_L, ω_R]` [rad/s] (`r=0.0325 m`, `L=0.17 m`) |
| `/duckie/camera/image_raw` | 토픽 · `sensor_msgs/Image` | Isaac Sim | `line_follower` | 전방 카메라 영상 (640×480, bgr8) |
| `/duckie_led_control` | 서비스 · `duckie_interfaces/srv/SetLed` | `mission_manager` | `duckie_led_server` | 요청 `color`: `"red"` \| `"green"` \| `"blue"` \| `"off"` |
| `/duckie/led_state` | 토픽 · `std_msgs/String` | `duckie_led_server` | Isaac Sim | LED 상태 문자열 (`red` \| `green` \| `blue` \| `off`) |
| `/so101/joint_states` | 토픽 · `sensor_msgs/JointState` | Isaac Sim | `so101_waypoint`, `leader_teleop` | 관절 6개 현재각 [rad] |
| `/so101/joint_command` | 토픽 · `sensor_msgs/JointState` | `so101_waypoint` 또는 `leader_teleop` (단독 1개만) | Isaac Sim | 관절 6개 목표각 [rad] |
| `/mission/arrived` | 토픽 · `std_msgs/Bool` | `line_follower` | `mission_manager` | 빨간 정지선 도킹 허용 범위 안 정지 시 `true` 1회 발행 |
| `/mission/load_start` | 토픽 · `std_msgs/Bool` | `mission_manager` | `so101_waypoint` | 경로점 적재 시작 (`true`) |
| `/mission/loaded` | 토픽 · `std_msgs/Bool` | `so101_waypoint` | `mission_manager` | 9단계 경로점 적재 완료 시 `true` 발행 |
| `/mission/failed` | 토픽 · `std_msgs/String` | `line_follower` | `mission_manager` | 실패 사유 (예: `line_search_timeout`) |

- **SO-101 관절 순서 (6 DOF):** `shoulder_pan`, `shoulder_lift`, `elbow_flex`, `wrist_flex`, `wrist_roll`, `gripper` (단위 `rad`, 그리퍼 `1.0` = 열림 / `0.0` = 닫힘)

### 미션 신호 중복 수신 · 재실행 방지
- `line_follower`: 도킹 완료 시 `self.arrived = True`로 상태를 잠그고 `/mission/arrived`를 1회만 발행한 뒤 정지한다.
- `mission_manager`: 상태 머신(`FOLLOW` → `ARRIVED` → `LOADING` → `DONE`/`STOP`)을 검사해 현재 상태와 맞지 않는 중복 신호는 `[ignored]` 로그를 남기고 무시한다.
- `so101_waypoint` / `leader_teleop`: 실행 중·완료 후(`is_running`, `is_done`) 중복 `/mission/load_start`를 차단하고, `/so101/joint_command`에 다른 발행자가 감지되면 `leader_teleop`이 즉시 종료된다.

---

## 3. 디렉터리 구조

```text
.
├── duckie_interfaces/                  # 커스텀 서비스 정의 (srv/SetLed.srv)
├── logistics_pkg/                      # ROS 2 제어·비전·미션·원격조작 패키지
│   ├── config/so101_waypoints.json     # 9단계 SO-101 경로점·시퀀스 설정
│   ├── launch/integrated_mission.launch.py
│   └── logistics_pkg/                  # 노드 6종 (driver, led, line, waypoint, manager, teleop)
├── usd/                                # Isaac Sim 장면(scene_partA_1.usd)과 SO-101 모델(so101_new_calib/)
│   └── README.md
├── lerobot/                            # Part B-2 실물 SO-101 보정·녹화·학습·평가 명령 및 설정
│   ├── README.md
│   ├── commands.sh
│   ├── act_train_config.yaml
│   └── calibration/                  # leader_g2.json, follower_g2.json 보정 파일
├── tools/
│   └── leader_read.py                  # Jetson 컨테이너에서 리더암 포트 탐색·관절값(0~4095) 출력
├── LICENSE                             # MIT License
├── .gitignore
└── README.md
```

---

## 4. Isaac Sim 장면 준비

- **모델 및 장면 파일 위치:** `usd/scene_partA_1.usd` (Duckiebot 모델, SO-101 6관절 Articulation, 검은 라인·빨간 정지선·빨간 큐브·적재함 및 ROS 2 Bridge Action Graph 포함)
  - 장면은 SO-101 모델을 `usd/so101_new_calib/so101_new_calib.usda`에서 참조로 불러온다. 이 폴더가 없으면 SO-101이 빠진 채로 열린다.
  - 상세 모델 구성 및 물리 설정은 [`usd/README.md`](usd/README.md)를 참고한다.
  - **버전 안내:** 장면 작성과 시험 기록(A·B·I 시험)은 Isaac Sim **6.2.0**에서 진행했다. 학교 실습실 PC는 Isaac Sim **5.1.0**이므로, 5.1.0에서 열 때는 Play 후 ROS 2 Bridge Action Graph의 토픽(`/duckie/camera/image_raw`, `/duckie/wheel_cmd`, `/so101/joint_states`, `/so101/joint_command`)이 `ros2 topic list`에 모두 나오는지 먼저 확인한다.
- **장면 열기와 실행 순서:**
  1. 시뮬레이션 PC에서 `ROS_DOMAIN_ID=0`을 설정하고 Isaac Sim(6.2.0 권장, 학교 PC는 5.1.0)을 실행한다.
  2. `File -> Open`으로 `usd/scene_partA_1.usd`를 연다.
  3. 좌측 툴바의 **Play** 버튼을 눌러 물리 시뮬레이션과 ROS 2 Bridge를 시작한다.
  4. WSL Ubuntu 22.04 (ROS 2 Humble) 터미널에서 아래 워크스페이스 빌드 후 노드 또는 통합 런치 파일을 실행한다.

---

## 5. Part A: Duckiebot 실행

### 5.1 워크스페이스 클론 및 빌드 (최초 1회)

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone https://github.com/ZZIMKA-930/robotics2026-final-2.git robotics2026-final-2

cd ~/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
export ROS_DOMAIN_ID=0
```

### 5.2 개별 노드 실행 및 R1 검증

```bash
# 개별 노드 실행 (각 터미널에서 source ~/ros2_ws/install/setup.bash 후 실행)
ros2 run logistics_pkg duckie_driver
ros2 run logistics_pkg duckie_led_server
ros2 run logistics_pkg line_follower

# R1 기능 검증 (LED 서비스 / 고수준 주행 명령)
ros2 service call /duckie_led_control duckie_interfaces/srv/SetLed "{color: 'green'}"
ros2 topic pub --once /duckie/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}, angular: {z: 0.0}}"
```

### 영상처리 최종 파라미터 (`line_follower.py`, 640×480)

| 구분 | 파라미터 / 항목 | 적용 값 | 비고 |
| --- | --- | --- | --- |
| ROI | 라인 추종 영역 | `y = 0.60h ~ h` (288~479 px) | 하단 40% |
| 라인 검출 | 이진화 · 필터 | `GaussianBlur(5×5)` + Otsu | `std < 12` 제외, `M['m00'] > 500`, 빨간 영역 제외 |
| 정지선 | HSV · 최소 픽셀 | H `0~10` / `170~179`, S ≥ 70, V ≥ 50 / `1200` | 분홍 저채도 대응 |
| 도킹 정지 | `stop_top_y` · 하단 | `top_y >= 360` AND `bottom_y >= h - 15` | `y ≈ 1.10 m` 정지 (오차 앞뒤 -0.4~+1.8 cm, 좌우 0.3 cm, 방향 약 1.2°) |
| 주행 제어 | `base` / `slow` / `kp` | `0.12` / `0.04` m/s / `0.0045` | 정지선 감지 시 감속, P 조향 |
| 이탈 복구 | `search_omega` / `timeout` | `0.45` rad/s / `10.0` s | `last_err` 방향 제자리 회전 재탐색 후 `/mission/failed` 정지 |

---

## 6. Part B-1: SO-101 시뮬레이션 실행 (R3 · R4)

```bash
# R3: 경로점 모드
ros2 run logistics_pkg so101_waypoint --ros-args -p mode:=waypoint

# R4: 실물 리더암 원격조작 모드 (경로점 모드와 동시 실행 금지)
sudo chmod 666 /dev/ttyACM0
ros2 run logistics_pkg leader_teleop --ros-args -p mode:=teleop -p port:=/dev/ttyACM0
```

- **모드 분리:** `so101_waypoint`와 `leader_teleop`은 모두 `/so101/joint_command`를 발행하므로 동시 실행하지 않으며, `integrated_mission.launch.py`에는 `so101_waypoint`만 포함한다. `leader_teleop`은 시작 시 `/so101/joint_command`의 다른 발행자가 감지되면 자동으로 종료한다.
- **경로점 제어 (R3):** `so101_waypoints.json`의 9단계 시퀀스(`q0_ready` → `q1_approach` → `q2_down` → `q2_grasp` → `q3_lift` → `q4_move` → `q5_release` → `q4_open` → `q0_ready`)를 60 Hz 3차 다항식 보간(`s = 3t² - 2t³`)으로 발행하며, 대기(`then_wait`) 중에도 60 Hz로 목표 자세를 유지한다.
- **원격조작 데이터 경로 (R4):** `leader_teleop.py`는 실물 Leader Arm이 USB 시리얼로 연결된 호스트(실습 환경: Jetson/노트북, Windows+WSL 단일 PC 구성 시 `usbipd`로 시리얼 포트 전달 가능)에서 Feetech STS3215 관절값(`0~4095`)을 직접 읽어 보정값(`lerobot/calibration/leader_g2.json`의 관절별 range 중앙값)으로 라디안 변환한 뒤, 동일 ROS 2 도메인(`ROS_DOMAIN_ID=0`)의 `/so101/joint_command` 토픽으로 실시간 발행한다(목표 50 Hz, 실측 47~48 Hz). Isaac Sim PC의 ROS 2 Bridge가 해당 토픽을 구독해 가상 SO-101에 반영한다.
- **리더암 포트 확인 (Jetson):** 리더암이 Jetson에 연결된 경우 컨테이너 안에서 `python3 -u tools/leader_read.py --scan`으로 어느 포트가 리더암인지 찾고, `--port /dev/ttyACM0`으로 관절값(`T <시각> p1~p6`, 50 Hz)을 확인한다. 모터 읽기 패킷은 `leader_teleop.py`와 같다.

---

## 7. Part B-2: 실물 SO-101 ACT 모방학습 (R5)

상세 실행 스크립트 및 하이퍼파라미터 설정은 [`lerobot/README.md`](lerobot/README.md), [`lerobot/commands.sh`](lerobot/commands.sh), [`lerobot/act_train_config.yaml`](lerobot/act_train_config.yaml)에 정리되어 있다.

- **데이터셋 (`so101_pick_g2_v2`):**
  - 카메라: 손목 카메라 1대 (640×480, 25 fps)
  - 규모: 유효 시연 **50 에피소드** (학습 위치 P1~P5 각 10회, 총 24,950 프레임, 무효 0건)
- **학습 설정 (`act_final_g2`):**
  - 환경: Google Colab Tesla T4 GPU (약 1시간 45분 소요)
  - 하이퍼파라미터: `steps=20,000`, `batch_size=8`, `chunk_size=100`
  - 손실 수렴: step 200 `6.91` → 5k `0.39` → 10k `0.20` → 20k **`0.126`**
- **평가 실행 및 결과 (Jetson Orin NX 배포, `lerobot-rollout --strategy.type=episodic` 무개입 실행 10회, 시도당 제한 시간 20초):**
  - 학습 위치 (P1~P5): **4/5 (80%)** 성공 (대표 시도 약 18초)
  - 새 위치 (N1~N2): **0/5 (0%)** (인접 학습 지점 쪽으로 치우쳐 허공 파지)
  - 전체 성공률: **4/10 (40%)**
- **데이터셋 · 모델 다운로드:** 상단 Google Drive 공유 링크 참고 (`lerobot/README.md`에 다운로드 및 Jetson 배치 절차 기재)

---

## 8. 통합 미션 실행 (R6)

```bash
# 1) Isaac Sim에서 usd/scene_partA_1.usd를 열고 Play (ROS_DOMAIN_ID=0)
# 2) 아래 런치 파일 1회 실행 후 사람 개입 없이 1~5단계 자동 완료
source ~/ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=0
ros2 launch logistics_pkg integrated_mission.launch.py
```

- **검증 결과 (I-01~I-03 3회 연속 성공):** 총 소요 시간 `64.8 s` / `75.7 s` / `64.0 s` (SO-101 경로점 적재 구간 `21.0~21.1 s`)

### 미션 상태 전이도

```text
[시작] (LED: red) -> FOLLOW (v=0.12 m/s, 정지선 감지 시 0.04 m/s)
  ├─ 라인 유실 (M['m00'] <= 500) -> last_err 방향 제자리 회전 재탐색 (ω=0.45 rad/s)
  │    ├─ 라인 재검출 -> FOLLOW 복귀
  │    └─ 10초 초과 (/mission/failed) -> STOP (LED: red)
  └─ 도킹 정지 (/mission/arrived) -> ARRIVED (LED: green) -> LOADING (/mission/load_start)
       ├─ 60초 초과 또는 /mission/failed -> STOP (LED: red)
       └─ 적재 완료 (/mission/loaded) -> DONE (LED: blue)
```

---

## 9. 시험 방법

| 시험 ID | 초기 조건 | 기대 동작 |
| --- | --- | --- |
| `R1-01~R1-04` | Duckiebot 정지 | LED 3색 전환 / 좌우 바퀴 독립 구동 / 전진·회전·정지 / 카메라 영상 수신 |
| `A-01~A-03` | 출발 S1~S3 (직선·곡선) | 라인 추종 후 도킹 허용 범위(앞뒤 ±3 cm, 좌우 +2/-4 cm, 방향 ±10°) 안에 정지 |
| `A-04` | 출발 S4 (라인 미검출) | 전진하지 않고 제자리 회전 재탐색 (10초 초과 시 `/mission/failed` 발행 후 정지) |
| `B-01~B-03` | SO-101 홈(`q0_ready`), 큐브 고정 | 9단계 경로점으로 큐브 적재, 그리퍼 개방·복귀 후에도 적재함 내 유지 |
| `T-01` | 실물 Leader Arm 연결 | 관절 6개 및 그리퍼가 가상 SO-101에 동일 방향으로 실시간 반영 (47~48 Hz) |
| `I-01~I-03` | 출발 S1~S3 | 1~5단계 무개입 자동 진행, `/mission/loaded` 수신 후 LED `blue`로 종료 |
| `I-04` | 적재 중 `so101_waypoint` 종료 | 60초 타임아웃 후 `STOP` 전이 (LED `red`) |

- **ACT 평가 절차 (R5):** 학습 위치 P1~P5 각 1회(총 5회) + 미학습 새 위치 N1~N2 총 5회 = **총 10회**, 사람 개입 없는 순수 ACT 정책 실행, 제한 시간 **20초** 적용 (녹화 `episode_time_s=20`과 동일)

---

## 10. 팀원 및 역할

| 팀원 | 담당 역할 (구체적 산출물) | 기여도 |
| --- | --- | --- |
| **김민엽** | Isaac Sim 장면(USD) 구성, Duckiebot·SO-101 물리·브리지 설정, 시뮬레이션 시험 | 25% |
| **김은수** | `logistics_pkg` ROS 2 제어 노드(`line_follower`, `so101_waypoint`, `mission_manager`) 구현 | 25% |
| **김형겸** | 실물 SO-101 50 에피소드 수집(`so101_pick_g2_v2`), ACT 학습(`act_final_g2`)·평가, R4/R6 코드 점검 | 25% |
| **이학준** | 1분 시연 영상 편집, 최종 보고서·발표자료·README 취합 및 정리 | 25% |
