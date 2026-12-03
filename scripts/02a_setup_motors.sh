#!/bin/bash
# ONLY for a freshly assembled arm whose servos still have the factory id (1) and baudrate.
# Skip it if your kit came with the servos already set up. Usage: scripts/02a_setup_motors.sh follower|leader
# It asks you to connect ONE servo at a time (gripper first, then up the arm to the base) and writes its id.
# Label each servo as you go. Do this BEFORE assembling the arm around them.
source "$(dirname "$0")/_common.sh"
case "${1:-}" in
  follower) need_port "$FOLLOWER_PORT" follower
            run lerobot-setup-motors --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" ;;
  leader)   need_port "$LEADER_PORT" leader
            run lerobot-setup-motors --teleop.type=so101_leader --teleop.port="$LEADER_PORT" ;;
  *) echo "usage: $0 follower|leader" >&2; exit 2 ;;
esac
