# 실물 SO-101 캘리브레이션 파일 (`lerobot/calibration/`)

13주차(12-10)에 만든 보정값을 R5 시연 녹화·ACT 평가와 R4 원격조작에 그대로 사용했다.

| 파일 | 장치 | USB 장치 (by-id) | 사용처 |
| --- | --- | --- | --- |
| `follower_g2.json` | Follower Arm | `usb-1a86_USB_Single_Serial_5AB9068498-if00` | R5 녹화·평가 |
| `leader_g2.json` | Leader Arm | `usb-1a86_USB_Single_Serial_5AB9069086-if00` | R5 녹화, R4 `leader_teleop.py` |

## 보정값 (drive_mode 전부 0)

| 관절 (id) | follower homing_offset | follower 범위 | leader homing_offset | leader 범위 |
| --- | --- | --- | --- | --- |
| shoulder_pan (1) | 1554 | 791 ~ 3372 | 1900 | 773 ~ 3336 |
| shoulder_lift (2) | −1117 | 819 ~ 3193 | −1839 | 844 ~ 3205 |
| elbow_flex (3) | −929 | 901 ~ 3053 | −1043 | 881 ~ 3084 |
| wrist_flex (4) | 1991 | 901 ~ 3129 | −1681 | 876 ~ 3161 |
| wrist_roll (5) | 1077 | 0 ~ 4095 | −184 | 0 ~ 4095 |
| gripper (6) | −1834 | 1572 ~ 3055 | −1561 | 1466 ~ 2642 |

## `leader_teleop.py` 파라미터와의 관계

`zero_ticks`, `signs`, `gripper_min/max`는 LeRobot 보정 파일에 직접 있는 항목이 아니라, `leader_teleop.py`가 `leader_g2.json`에서 계산해 기본값으로 넣은 값이다.

- `zero_ticks` = 관절별 `(range_min + range_max) / 2` = `[2054.5, 2024.5, 1982.5, 2018.5, 2047.5, 2054.0]`
- `signs` = `[1.0, 1.0, 1.0, 1.0, 1.0, 1.0]` (모든 관절 `drive_mode = 0`, 방향 반전 없음)
- `gripper_min` / `gripper_max` = 그리퍼 `range_min` / `range_max` = `1466` / `2642` (`0.0 = closed` ~ `1.0 = open`)
- 변환식: 관절 1~5 `rad = sign × (tick − zero_tick) × 2π / 4096`
