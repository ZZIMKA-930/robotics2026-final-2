#!/usr/bin/env bash
# ==============================================================================
# 2026 로보틱스 기말 프로젝트 2조 — Part B-2 실물 SO-101 ACT 실행 명령어 모음
# 실행 전 포트(/dev/ttyACM*), 카메라 인덱스, 캘리브레이션 ID를 실제 환경에 맞게 확인하세요.
# ==============================================================================

set -e

LEADER_PORT="/dev/ttyACM0"
FOLLOWER_PORT="/dev/ttyACM1"
LEADER_ID="my_leader_robot"
FOLLOWER_ID="follower_g2"          # 반드시 녹화 당시 사용한 Follower 캘리브레이션 ID와 일치시킬 것
CAMERA_INDEX="0"                   # 손목 카메라 (640x480, 25 fps)
DATASET_REPO_ID="team2/so101_pick_g2_v2"
POLICY_DIR="./outputs/train/act_final_g2/checkpoints/last/pretrained_model"

# ------------------------------------------------------------------------------
# 1) Leader / Follower 보정 (Calibration)
# ------------------------------------------------------------------------------
# lerobot-calibrate \
#   --teleop.type=so101_leader \
#   --teleop.port="${LEADER_PORT}" \
#   --teleop.id="${LEADER_ID}"
#
# lerobot-calibrate \
#   --robot.type=so101_follower \
#   --robot.port="${FOLLOWER_PORT}" \
#   --robot.id="${FOLLOWER_ID}"

# ------------------------------------------------------------------------------
# 2) 시연 데이터 녹화 (P1~P5 각 10회, 총 50 유효 에피소드 / 24,950 프레임)
# ------------------------------------------------------------------------------
# lerobot-record \
#   --robot.type=so101_follower \
#   --robot.port="${FOLLOWER_PORT}" \
#   --robot.id="${FOLLOWER_ID}" \
#   --robot.cameras="{ wrist: {type: opencv, index_or_path: ${CAMERA_INDEX}, width: 640, height: 480, fps: 25}}" \
#   --teleop.type=so101_leader \
#   --teleop.port="${LEADER_PORT}" \
#   --teleop.id="${LEADER_ID}" \
#   --dataset.repo_id="${DATASET_REPO_ID}" \
#   --dataset.num_episodes=50 \
#   --dataset.fps=25 \
#   --dataset.single_task="Pick up the red cube and place it into the box."

# ------------------------------------------------------------------------------
# 3) Google Colab (Tesla T4) ACT 정책 학습 (20,000 steps, batch 8, 약 1시간 45분)
# ------------------------------------------------------------------------------
# lerobot-train \
#   --dataset.repo_id="${DATASET_REPO_ID}" \
#   --policy.type=act \
#   --policy.chunk_size=100 \
#   --policy.n_action_steps=100 \
#   --batch_size=8 \
#   --steps=20000 \
#   --output_dir=outputs/train/act_final_g2 \
#   --job_name=act_final_g2 \
#   --policy.device=cuda

# ------------------------------------------------------------------------------
# 4) Jetson Orin 실물 ACT 평가 실행 (학습 위치 P1~P5 5회 + 새 위치 N1~N2 5회 = 10회)
# ------------------------------------------------------------------------------
# lerobot-record \
#   --robot.type=so101_follower \
#   --robot.port="${FOLLOWER_PORT}" \
#   --robot.id="${FOLLOWER_ID}" \
#   --robot.cameras="{ wrist: {type: opencv, index_or_path: ${CAMERA_INDEX}, width: 640, height: 480, fps: 25}}" \
#   --policy.path="${POLICY_DIR}" \
#   --dataset.repo_id="team2/eval_act_final_g2" \
#   --dataset.num_episodes=10 \
#   --dataset.single_task="Pick up the red cube and place it into the box."
