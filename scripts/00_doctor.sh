#!/bin/bash
# Checks the install and the connections. Safe to run any time: it moves nothing.
source "$(dirname "$0")/_common.sh"
ok(){ echo "  ok   $*"; }; bad(){ echo "  FAIL $*"; FAILED=1; }; FAILED=0
echo "Software"
command -v lerobot-record >/dev/null && ok "lerobot CLI on PATH ($(python -c 'import lerobot;print("lerobot",lerobot.__version__)' 2>/dev/null))" || bad "lerobot not installed or env not active (see README → Install)"
python -c "import scservo_sdk" 2>/dev/null && ok "feetech servo SDK" || bad "feetech SDK missing: pip install 'lerobot[feetech]'"
command -v ffmpeg >/dev/null && ok "ffmpeg" || bad "ffmpeg missing (needed to encode episode videos)"
echo "Arms"
for p in "FOLLOWER_PORT:follower" "LEADER_PORT:leader"; do
  v="${p%%:*}"
  if [ -e "${!v}" ]; then
    if [ -r "${!v}" ] && [ -w "${!v}" ]; then ok "${p##*:} at ${!v}"; else bad "no read/write permission on ${!v} (Linux: sudo usermod -aG dialout \$USER, then log out and in)"; fi
  else bad "${p##*:} not at ${!v}"; fi
done
echo "Cameras"
for v in CAMERA1 CAMERA2 CAMERA3; do
  c="${!v:-}"; [ -z "$c" ] && continue
  if [[ "$c" =~ ^[0-9]+$ ]]; then  # a camera index: /dev/videoN exists on Linux only, so on macOS just report it
    [ "$(uname)" = Linux ] || { ok "$v is camera index $c (not checked on macOS: run scripts/03_find_cameras.sh)"; continue; }
    c="/dev/video$c"
  fi
  [ -e "$c" ] && ok "$v at $c" || bad "$v not at $c"
done
echo "Calibration files"
for id in "$FOLLOWER_ID" "$LEADER_ID"; do
  f=$(ls ~/.cache/huggingface/lerobot/calibration/*/*/"$id".json 2>/dev/null | head -1)  # robots/so_follower/<id>.json, teleoperators/so_leader/<id>.json
  [ -n "$f" ] && ok "$id: $f" || bad "no calibration for $id yet (scripts/02_calibrate.sh)"
done
echo "Compute"
python - <<'P' 2>/dev/null || echo "  (torch not importable)"
import torch
print("  torch", torch.__version__, "| cuda:", torch.cuda.is_available(), "| mps:", getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
P
exit $FAILED
