# isaac_sim — Isaac Sim 장면 + 스크립트 (팀원1)

## 구성
| 경로 | 내용 |
|---|---|
| `scene/scene_partA_1.usd` | 통합 장면 (Isaac Sim 6.2, 집 PC). 팔 참조 경로가 `E:\robotics_gimal\SO101\...` 절대경로 → 다른 PC에서는 Isaac 5.1 학교 장면 사용 |
| `scene/so101_new_calib/` | SO-101 URDF 를 6.2 importer 로 변환한 USD (Physics variant = `physx` 필수) |
| `scripts/build_*.py` | Duckiebot / SO101_Graph / LED_Graph 생성 |
| `scripts/fix_*.py` | 장면 보정 (집게 물리, 라인 무광 검정, Duckiebot 그림자 끄기, 팔 Physics variant 복구) |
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

## R2 결과 요약
| 케이스 | 시작 (x, y, yaw) | 결과 | 앞뒤 오차 | 좌우 오차 |
|---|---|---|---|---|
| A | (0.10, 0.00, 0°) | 적재 성공 | +5.5 cm | −0.3 cm |
| B | (0.10, 0.03, 0°) | 적재 성공 | +4.4 cm | −0.3 cm |
| C | (0.10, −0.03, 15°) | 적재 성공 (라인 재질 수정 후) | +9.9 cm | −0.2 cm |
| D | (0.40, 0.00, −20°) | 적재 성공 | +4.0 cm | −0.3 cm |
| L | (0.50, 0.30, 90°) | 10초 탐색 → `/mission/failed` → STOP (LED red) | – | – |

정지 판단 시점은 매번 같음 (top_y 360~362). 앞뒤 오차는 정지 명령 후 미끄러짐 차이.
