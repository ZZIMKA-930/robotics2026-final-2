# Part B-2: 실물 SO-101 ACT 모방학습 (`lerobot/`)

실물 SO-101 (Leader / Follower Arm + NVIDIA Jetson Orin NX + 손목 카메라 1대)에서 수행한 보정, 시연 데이터 수집, Google Colab ACT 학습, Jetson 배포 및 평가 설정을 정리한 디렉터리이다.

## 1. 파일 구성

- `commands.sh`: 실제로 실행한 명령의 기록 (녹화 → Colab 학습 → Jetson 모델 배치 → 시험 실행 → 정식 평가). 한 번에 실행하는 스크립트가 아니며, 녹화 명령은 데이터셋 meta로 복원한 것이다.
- `act_train_config.yaml`: 데이터셋 요약, 학습 하이퍼파라미터, 손실 수렴 로그 및 10회 평가 결과 요약
- `calibration/`: 실물 Leader/Follower 보정 파일 (`leader_g2.json`, `follower_g2.json`, 13주차 보정값을 녹화·평가에 그대로 사용)

## 2. 데이터셋 및 학습 모델 다운로드

- **데이터셋 (`so101_pick_g2_v2`):** [Google Drive 폴더](https://drive.google.com/drive/folders/1a5R2TDiBtmskQFEpxD5KM9JK8rXOr_l7?usp=sharing)
  - 손목 카메라 1대 (640×480, 25 fps)
  - 총 50개 유효 에피소드 (학습 위치 P1~P5 각 10회, 총 24,950 프레임)
- **학습된 ACT 체크포인트 (`act_final_g2`):** [Google Drive 폴더](https://drive.google.com/drive/folders/1a5R2TDiBtmskQFEpxD5KM9JK8rXOr_l7?usp=sharing) (step 20000 + 비교용 10000·15000)
  - Google Colab Tesla T4, `20,000 steps`, `batch_size=8`, `chunk_size=100` (약 1시간 45분)
  - 손실 수렴: `step 200: 6.91` → `5k: 0.39` → `10k: 0.20` → `20k: 0.126`

## 3. 주의사항 (캘리브레이션 ID 일치 검증)

실물 정책 평가 실행(`lerobot-rollout`) 시 반드시 **데이터 녹화에 사용한 것과 동일한 Follower 캘리브레이션 ID**를 지정해야 한다. 캘리브레이션 ID가 불일치할 경우 그리퍼가 과도하게 벌어지거나 관절 영점이 틀어지므로, `calibration/` 내 녹화 당시 보정 파일을 확인한 뒤 실행한다.

## 4. 평가 결과 요약 (총 10회, 순수 ACT 무개입 실행)

- 평가 방식: `lerobot-rollout --strategy.type=episodic`을 **1회씩** 실행 (`--dataset.num_episodes=1`, 제한 시간 20초, reset 5초). 처음에는 10회 연속 실행을 시도했으나 2회차부터 시작 자세가 달라져 1회씩 실행으로 바꿨다.
- 녹화 데이터셋 확인: `so101_pick_g2_v2/meta/info.json`의 `total_episodes = 50`

| 평가 구분 | 큐브 위치 | 성공 / 시도 | 성공률 | 주요 관찰 |
| --- | --- | --- | --- | --- |
| 학습 위치 | P1~P5 (각 1회) | 4 / 5 | 80% | 무개입 자율 파지·상자 투하 성공 (대표 시도 약 18초) |
| 새 위치 | N1~N2 (총 5회) | 0 / 5 | 0% | 인접 학습 지점 쪽으로 치우쳐 이동해 허공 파지 |
| **전체** | **10회** | **4 / 10** | **40%** | 학습 위치는 안정적, 미학습 위치 일반화 한계 |
