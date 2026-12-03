#!/bin/bash
# Sourced by every script. Loads config.env, builds the camera string, and supports DRY=1 (print the command, don't run it).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$ROOT/config.env" ]; then
  # shellcheck disable=SC1091
  source "$ROOT/config.env"
elif [ -n "${DRY:-}" ]; then
  echo "(no config.env: using config.env.example for this dry run)" >&2
  # shellcheck disable=SC1091
  source "$ROOT/config.env.example"
else
  echo "No config.env. Run:  cp config.env.example config.env  and edit it." >&2
  exit 1
fi

# {camera1: {type: opencv, index_or_path: ..., width: .., height: .., fps: ..}, ...}
build_cameras() {
  local out="" name var val
  for var in CAMERA1 CAMERA2 CAMERA3; do
    val="${!var:-}"
    [ -z "$val" ] && continue
    name="camera${var#CAMERA}"
    # a bare number is a /dev/video index, anything else is a path
    [[ "$val" =~ ^[0-9]+$ ]] || val="\"$val\""
    out+="${out:+, }$name: {type: opencv, index_or_path: $val, width: $CAM_WIDTH, height: $CAM_HEIGHT, fps: $FPS}"
  done
  [ -n "$out" ] || { echo "No camera set in config.env (CAMERA1)." >&2; exit 1; }
  echo "{$out}"
}

need_port() {  # need_port <path> <label>  (skipped for DRY=1)
  [ -n "${DRY:-}" ] && return 0
  [ -e "$1" ] || { echo "$2 not found at $1. Plug it in and run scripts/01_find_ports.sh, then fix config.env." >&2; exit 1; }
}

# run <cmd...>: print it and run it, or only print it when DRY is set
run() {
  printf '+'; printf ' %q' "$@"; echo
  [ -n "${DRY:-}" ] || "$@"
}
