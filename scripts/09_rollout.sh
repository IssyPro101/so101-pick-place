#!/bin/bash
# Run a trained policy on the arm. Usage: scripts/09_rollout.sh <path-to-pretrained_model> [extra lerobot-rollout flags]
# e.g.  scripts/09_rollout.sh outputs/train/act_so101-pick-place/checkpoints/last/pretrained_model
# Set up the scene as it was in the demos (same lights, same camera positions, object in the range you recorded).
# Keep a hand on Ctrl+C. Cameras are used by one program at a time: close the viewer/teleop first.
# The first runs should use MAX_STEP=10 (caps degrees per tick) so a bad policy can't whip the arm.
source "$(dirname "$0")/_common.sh"
CKPT="${1:?usage: $0 <path-to-pretrained_model>}"; shift
[ -n "${DRY:-}" ] || [ -f "$CKPT/model.safetensors" ] || { echo "no model.safetensors in $CKPT" >&2; exit 1; }
need_port "$FOLLOWER_PORT" follower
EXTRA=(); [ -n "${MAX_STEP:-}" ] && EXTRA+=(--robot.max_relative_target="$MAX_STEP")
run lerobot-rollout --strategy.type=base --policy.path="$CKPT" --policy.device="$DEVICE" \
  --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" \
  --robot.cameras="$(build_cameras)" --task="$TASK" --fps="$FPS" --display_data=true ${EXTRA[@]+"${EXTRA[@]}"} "$@"
