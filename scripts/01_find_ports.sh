#!/bin/bash
# Identify which USB serial port is the leader and which is the follower.
# lerobot-find-port asks you to unplug one arm's USB cable and tells you which port disappeared. Run it once per arm.
source "$(dirname "$0")/_common.sh"
echo "Stable names (put these in config.env, they don't swap between plug-ins):"
ls -l /dev/serial/by-id/ 2>/dev/null || echo "  none (macOS: use the /dev/tty.usbmodem* paths below)"
ls /dev/tty.usbmodem* 2>/dev/null || true
echo
echo "Now the interactive finder. Do it for ONE arm, note the port, then run it again for the other."
run lerobot-find-port
