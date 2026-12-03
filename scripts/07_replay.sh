#!/bin/bash
# Replay one recorded episode's actions on the follower. Usage: scripts/07_replay.sh [episode-index, default 0]
# Clear the workspace first: the arm repeats the recorded motion with no camera feedback.
# A cheap check that calibration and recording are consistent: the replay should look like the demo.
source "$(dirname "$0")/_common.sh"
need_port "$FOLLOWER_PORT" follower
run lerobot-replay --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" \
  --dataset.repo_id="$DATASET_ID" --dataset.episode="${1:-0}"
