#!/bin/bash
# Drive the follower with the leader and watch the cameras in the Rerun viewer. Ctrl+C to stop.
# Do this before recording anything: if it doesn't feel right here, the dataset won't either.
# Set MAX_STEP (degrees per tick, e.g. MAX_STEP=10) to cap how far the follower may jump in one step: a good safety net on the first run.
source "$(dirname "$0")/_common.sh"
need_port "$FOLLOWER_PORT" follower; need_port "$LEADER_PORT" leader
EXTRA=(); [ -n "${MAX_STEP:-}" ] && EXTRA+=(--robot.max_relative_target="$MAX_STEP")
run lerobot-teleoperate \
  --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" \
  --robot.cameras="$(build_cameras)" \
  --teleop.type=so101_leader --teleop.port="$LEADER_PORT" --teleop.id="$LEADER_ID" \
  --fps="$FPS" --display_data=true ${EXTRA[@]+"${EXTRA[@]}"}
