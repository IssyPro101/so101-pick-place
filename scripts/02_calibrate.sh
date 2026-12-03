#!/bin/bash
# Calibrate an arm. Usage: scripts/02_calibrate.sh follower|leader
# 1. move the arm to the middle of its range when asked and press Enter
# 2. move EVERY joint through its full range when asked, then press Enter
# The gripper counts as a joint. Do both arms, and redo it if you re-seat a servo or change an id.
source "$(dirname "$0")/_common.sh"
case "${1:-}" in
  follower) need_port "$FOLLOWER_PORT" follower
            run lerobot-calibrate --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" ;;
  leader)   need_port "$LEADER_PORT" leader
            run lerobot-calibrate --teleop.type=so101_leader --teleop.port="$LEADER_PORT" --teleop.id="$LEADER_ID" ;;
  *) echo "usage: $0 follower|leader" >&2; exit 2 ;;
esac
