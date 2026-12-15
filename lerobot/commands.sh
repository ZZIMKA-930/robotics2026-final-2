#!/usr/bin/env bash
# 2조 기말 프로젝트 R5 · 실물 SO-101 ACT 모방학습 실행 명령 (lerobot 0.7.0, Jetson hansungai02)
# [C] = Jetson container 안 (root@hansungai03), [H] = Jetson 본체, [PC] = 노트북 PowerShell, [Colab] = Google Colab
# 이 파일은 순서대로 한 번에 실행하는 스크립트가 아니라, 실제로 실행한 명령의 기록이다.

# ---------------------------------------------------------------------------
# 0. 공통 설정 [C] (container에 들어갈 때마다)
# ---------------------------------------------------------------------------
ls -l /dev/serial/by-id/          # ...5AB9068498 = follower, ...5AB9069086 = leader (12-14: ACM0 / ACM1)
export F=/dev/ttyACM0  FID=follower_g2      # 캘리브레이션: lerobot/calibration/follower_g2.json
export L=/dev/ttyACM1  LID=leader_g2        # 캘리브레이션: lerobot/calibration/leader_g2.json
export CAMS="{ wrist: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 25} }"
cd /root/so101_lab

# ---------------------------------------------------------------------------
# 1. 시연 녹화 (so101_pick_g2_v2, 50회 = P1~P5 각 10회)
#    ※ 녹화 명령 원문은 Jetson 셸 기록에 남지 않음.
#      아래는 데이터셋 meta(info.json · tasks.parquet · episodes)와 팀 확인으로 복원한 명령.
#      확인된 값: robot_type so_follower, fps 25, 50 episodes, 24,950 frames,
#                 에피소드 길이 전부 499프레임(20초), wrist [480, 640, 3],
#                 task "Pick up the red cube and place it in the box",
#                 캘리브레이션 follower_g2 / leader_g2 (13주차 것 그대로, 팀 확인)
# ---------------------------------------------------------------------------
lerobot-record --robot.type=so101_follower --robot.port=$F --robot.id=$FID \
  --robot.cameras="$CAMS" \
  --teleop.type=so101_leader --teleop.port=$L --teleop.id=$LID \
  --dataset.repo_id=local/so101_pick_g2_v2 --dataset.no_stamp=true \
  --dataset.single_task="Pick up the red cube and place it in the box" \
  --dataset.num_episodes=1 --dataset.episode_time_s=20 --dataset.fps=25 \
  --dataset.push_to_hub=false --display_data=false --resume=true

# 데이터셋 확인 [H]
docker exec lerobot grep -E '"total_(episodes|frames)"' /root/.cache/huggingface/lerobot/local/so101_pick_g2_v2/meta/info.json

# 데이터셋 압축 → PC [H] / [PC]
docker exec lerobot tar czf /tmp/so101_pick_g2_v2.tar.gz -C /root/.cache/huggingface/lerobot/local so101_pick_g2_v2
docker cp lerobot:/tmp/so101_pick_g2_v2.tar.gz /tmp/so101_pick_g2_v2.tar.gz
# [PC] scp lerobot@192.168.50.12:/tmp/so101_pick_g2_v2.tar.gz "$env:USERPROFILE\Downloads\so101_pick_g2_v2.tar.gz"
# → Google Drive 내 드라이브/so101/ 에 업로드

# ---------------------------------------------------------------------------
# 2. 학습 [Colab] — 수업 노트북 SO101_ACT_Colab_학습_13주차.ipynb (lerobot 0.7.0, Tesla T4)
#    0번 셀만 수정: GROUP = "final_g2", DATASET_NAME = "so101_pick_g2_v2"
#    (STEPS 20000, BATCH_SIZE 8, SAVE_FREQ 1000)
#    셀 순서: 0 → 1 → 2 → 3 → 4 → 5(200 step 시험) → 6(Drive 백업) → 7(본 학습) → 8(내보내기)
#    노트북 7번 셀이 실제로 실행한 학습 명령:
# ---------------------------------------------------------------------------
# lerobot-train --dataset.repo_id=local/so101_pick_g2_v2 --dataset.root=/content/data/so101_pick_g2_v2 \
#   --policy.type=act --policy.device=cuda --policy.push_to_hub=false \
#   --batch_size=8 --steps=20000 --num_workers=2 --save_freq=1000 \
#   --output_dir=/content/outputs/train/act_final_g2 --job_name=act_final_g2
# 결과: 1:44:48, step 20000 loss 0.126 → Drive so101/act_final_g2_model.tar.gz (183M)
#       비교용 so101/act_final_g2_010000.tar.gz, act_final_g2_015000.tar.gz

# ---------------------------------------------------------------------------
# 3. Jetson에 모델 풀기 [PC] → [H]
# ---------------------------------------------------------------------------
# [PC] scp act_final_g2_model.tar.gz lerobot@192.168.50.12:~/so101_lab/
cd ~/so101_lab
sudo mkdir -p outputs/train/act_final_g2/checkpoints
sudo tar xzf act_final_g2_model.tar.gz -C outputs/train/act_final_g2/checkpoints
sudo ls outputs/train/act_final_g2/checkpoints/last/pretrained_model

# ---------------------------------------------------------------------------
# 4. 시험 실행 [C] — 큐브 없이 30초, 이후 큐브를 P1~P5에 놓고 60초
#    (끝나면 처음 자세로 돌아간 뒤 토크가 풀림 → 팔을 받칠 것)
# ---------------------------------------------------------------------------
lerobot-rollout --strategy.type=base \
  --policy.path=outputs/train/act_final_g2/checkpoints/last/pretrained_model \
  --robot.type=so101_follower --robot.port=$F --robot.id=$FID \
  --robot.cameras="$CAMS" \
  --task="Pick up the cube and put it in the box" \
  --fps=25 --duration=30 --device=cuda --display_data=false
# 60초: 위 명령에서 --duration=60

# ---------------------------------------------------------------------------
# 5. 정식 평가 [C] — 1회씩 실행 (NN = 01, 02, ... 매번 바꿈, 미시연 위치는 n01, n02 ...)
#    10회 연속(--dataset.num_episodes=10)은 2회차부터 시작 자세가 달라져 1회씩으로 변경
#    rollout 데이터셋 이름은 'rollout_'으로 시작해야 함 (lerobot 0.7.0)
#    ACT는 언어 입력을 쓰지 않으므로 task 문장이 녹화 때와 달라도 동작에 영향 없음
# ---------------------------------------------------------------------------
lerobot-rollout --strategy.type=episodic \
  --policy.path=outputs/train/act_final_g2/checkpoints/last/pretrained_model \
  --robot.type=so101_follower --robot.port=$F --robot.id=$FID \
  --robot.cameras="$CAMS" \
  --dataset.repo_id=local/rollout_eval_final_g2_01 --dataset.push_to_hub=false \
  --dataset.single_task="Pick up the cube and put it in the box" \
  --dataset.num_episodes=1 --dataset.episode_time_s=20 --dataset.reset_time_s=5 \
  --fps=25 --dataset.fps=25 --device=cuda --display_data=false
