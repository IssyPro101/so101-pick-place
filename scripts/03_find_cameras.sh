#!/bin/bash
# Lists connected cameras and saves one frame from each to outputs/captured_images/ so you can see which is which.
source "$(dirname "$0")/_common.sh"
cd "$ROOT"
echo "Stable camera paths (use these in config.env):"
ls -l /dev/v4l/by-id/ 2>/dev/null | grep -i "index0" || echo "  none found (macOS: use the indexes printed below)"
echo
run lerobot-find-cameras opencv --output-dir outputs/captured_images
