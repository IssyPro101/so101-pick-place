#!/bin/bash
# Code-as-policy needs the SO-101 URDF (for inverse kinematics). Fetches TheRobotStudio's official model, ~26 MB,
# into assets/SO-ARM100, pinned to the commit these scripts were tested with.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"; dest="$here/assets/SO-ARM100"
commit=a758567
if [ -f "$dest/Simulation/SO101/so101_new_calib.urdf" ]; then echo "already fetched: $dest"; exit 0; fi
mkdir -p "$here/assets"
git clone -q --filter=blob:none --sparse https://github.com/TheRobotStudio/SO-ARM100.git "$dest"
git -C "$dest" sparse-checkout set Simulation/SO101
git -C "$dest" checkout -q "$commit"
echo "fetched SO-101 model at $commit into $dest"
