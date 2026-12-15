# 실물 SO-101 캘리브레이션 파일 (`lerobot/calibration/`)

이 폴더에 실물 원격조작(R4) 및 ACT 데이터 수집·평가(R5)에 사용한 보정 JSON 파일을 배치하십시오.

- `my_leader_robot.json`: R4 원격조작(`leader_teleop.py`)에 사용한 Leader Arm 보정 파일
- `follower_g2.json` (또는 실제 녹화 시 사용한 Follower 보정 JSON): R5 ACT 녹화·평가에 사용한 Follower Arm 보정 파일

## `leader_teleop.py`에 반영된 실측 기준값
- `zero_ticks`: `[2054.5, 2024.5, 1982.5, 2018.5, 2047.5, 2054.0]`
- `signs`: `[1.0, 1.0, 1.0, 1.0, 1.0, 1.0]`
- `gripper_min`: `1466.0`, `gripper_max`: `2642.0` (`0.0 = closed` ~ `1.0 = open` 매핑)
