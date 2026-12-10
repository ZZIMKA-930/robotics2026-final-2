# isaac_sim — Isaac Sim 장면 + 스크립트 (팀원1)

## 구성
| 경로 | 내용 |
|---|---|
| `scene/scene_partA_1.usd` | 통합 장면 (Isaac Sim 6.2, 집 PC). 팔 참조 경로가 `E:\robotics_gimal\SO101\...` 절대경로 → 다른 PC에서는 Isaac 5.1 학교 장면 사용 |
| `scene/so101_new_calib/` | SO-101 URDF 를 6.2 importer 로 변환한 USD (Physics variant = `physx` 필수) |
| `scripts/build_*.py` | Duckiebot / SO101_Graph / LED_Graph 생성 |
| `scripts/fix_*.py`, `move_stop_line.py` | 장면 보정 (집게 물리, 라인 무광 검정, Duckiebot 그림자 끄기, 팔 Physics variant 복구, 정지선 3.3 cm 당김) |
| `r4/` | R4 원격조작 중계 (젯슨 leader_read → 노트북 relay → teleop_receiver, 보정값 teleop_calib.json) |
| `scripts/so101_check_tool.py` | 팔 단독 pick-and-place 점검 |
| `scripts/dock_sweep.py` | 도킹 허용오차 측정 (앞뒤 ±3 cm, 좌우 −4~+2 cm) |
| `scripts/r2_test.py` | R2 시작 자세 배치/측정 (A,B,C,D,L) |
| `scripts/r1_test.bat` | R1 자동 시험 (LED 3색, cmd_vel, 바퀴 개별) |
| `scripts/cam_snapshot.py` | 카메라 1프레임으로 line_follower 판정 재현 |
| `results/r1_logs/` | R1 기록: led_state / cmd_vel / wheel_cmd 토픽 echo 로그 (r1_test.bat 실행 중) |
| `results/r3_bag_A3/` | R3 기록: 통합 미션 1회 ros2 bag (팔 명령/상태, 바퀴, LED, 미션 토픽) |
| `results/R6_logs_1208/` | R6 통합 미션 3회 launch 로그 |
| `results/cam_*.png` | R2 진단 이미지 (C: 라인 저대비 → 수정 후 C2, L2: 자기 그림자) |

## 실행 순서 (집 PC, Pixi + ROS 2 Jazzy + Zenoh)
1. `pixi run zenoh` (계속 켜 둠)
2. `pixi run sim` → `scene_partA_1.usd` 열기 → ScriptNode 경고 Yes → Play
3. `pixi run ros2 launch logistics_pkg integrated_mission.launch.py`

`/duckie/wheel_cmd` 는 duckie_driver 가 JointState 로 직접 발행한다 (별도 어댑터 없음).

## R2 결과 (최종, 2026-12-10)
설정: 팀 코드 main `21e1208` (정지선 감속 `slow_speed` 0.04 m/s, 라인 재탐색 방향 = 마지막 err 쪽), 장면의 빨간 정지선 y = 1.267 (3.3 cm 당김, `move_stop_line.py`).
측정: `r2_test.py` measure (chassis ground truth, 평가용으로만 사용), 기준점 (1.50, 1.10), 허용 오차 진행 ±3 cm · 좌우 ±2 cm.

| 케이스 | 시작 (x, y, yaw) | 결과 | 진행 오차 | 좌우 오차 | 방향 오차 |
|---|---|---|---|---|---|
| A | (0.10, 0.00, 0°) | 적재 성공, LED blue | −0.2 cm | −0.3 cm | −1.2° |
| B | (0.10, 0.03, 0°) | 적재 성공, LED blue | +1.8 cm | −0.3 cm | −1.1° |
| C | (0.10, −0.03, 15°) | 적재 성공, LED blue | −0.4 cm | −0.3 cm | −1.2° |
| D | (0.40, 0.00, −20°) | 적재 성공, LED blue | +0.4 cm | −0.3 cm | −1.2° |
| L | (0.50, 0.30, 90°) | 라인 미검출 → 제자리 탐색 10초 → `/mission/failed` → STOP (LED red) | – | – | – |

### 개선 과정 (시험 → 원인 → 조치)
| 단계 | 현상 | 원인 | 조치 | 결과 |
|---|---|---|---|---|
| 1 | C: 출발 직후 반시계 회전, 뒤쪽 라인을 따라감 | 라인이 조명 반사로 회색(최소 밝기 167)으로 찍혀 ROI 표준편차 10.3 < 12 → "라인 없음" | 라인 재질 무광 검정 (`fix_line_material.py`) | std 90.5, 라인 인식 |
| 2 | L: 탐색 중 멀리 직진 | Duckiebot 자기 그림자를 라인으로 인식 | Duckiebot 메시 그림자 끔 (`fix_shadow.py`) | 10초 후 정상 STOP |
| 3 | 진행 오차 +4.0 ~ +9.9 cm (허용 밖, 적재는 성공) | 정지 명령 후 미끄러짐 (정지 판단 시점은 매번 top_y 360~362로 동일) | 팀원 2: slow_speed 0.06 → 0.04 | +3.2 ~ +3.5 cm로 일정해짐 |
| 4 | 진행 오차 일정하게 +3.3 cm | 정지선 위치 기준 편차 | 정지선 3.3 cm 당김 (`move_stop_line.py`) | −0.4 ~ +1.8 cm (허용 안) |
