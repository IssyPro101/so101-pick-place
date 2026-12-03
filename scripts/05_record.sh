#!/bin/bash
# Record demonstrations by teleoperating. Usage: scripts/05_record.sh [extra lerobot-record flags]
#   RESUME=1 scripts/05_record.sh   add more episodes to the existing dataset (use the same TASK and cameras)
# Keyboard while recording (focus the terminal/Rerun window): Right arrow = finish this episode early,
#   Left arrow = throw it away and redo it, Esc = stop and save what you have.
# NUM_EPISODES counts the episodes recorded in this run. Quality beats quantity: see docs/data-collection.md.
source "$(dirname "$0")/_common.sh"
need_port "$FOLLOWER_PORT" follower; need_port "$LEADER_PORT" leader
EXTRA=(); [ -n "${RESUME:-}" ] && EXTRA+=(--resume=true)
run lerobot-record \
  --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" \
  --robot.cameras="$(build_cameras)" \
  --teleop.type=so101_leader --teleop.port="$LEADER_PORT" --teleop.id="$LEADER_ID" \
  --dataset.repo_id="$DATASET_ID" --dataset.single_task="$TASK" \
  --dataset.num_episodes="$NUM_EPISODES" --dataset.episode_time_s="$EPISODE_TIME_S" --dataset.reset_time_s="$RESET_TIME_S" \
  --dataset.fps="$FPS" --dataset.push_to_hub="$PUSH_TO_HUB" \
  --display_data=true ${EXTRA[@]+"${EXTRA[@]}"} "$@"
