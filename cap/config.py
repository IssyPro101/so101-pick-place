"""Reads config.env (the same file the shell scripts use) so there is one place to set ports and cameras."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CALIB_DIR = ROOT / "calib"
OUT_DIR = ROOT / "outputs"
URDF = ROOT / "assets" / "SO-ARM100" / "Simulation" / "SO101" / "so101_new_calib.urdf"

DEFAULTS = {
    "FOLLOWER_PORT": "/dev/ttyACM0", "FOLLOWER_ID": "my_follower", "CAMERA1": "/dev/video0",
    "CAM_WIDTH": "640", "CAM_HEIGHT": "480", "FPS": "30",
    "MAX_STEP": "10",                       # degrees per control tick the follower may jump: a safety net
    "GRIPPER_OPEN": "60",                   # 0 closed .. 100 open
    "CAP_MODEL": "claude-sonnet-5-5",       # the model that writes the programs
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    for name in ("config.env", "config.env.example"):
        f = ROOT / name
        if f.exists():
            for line in f.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.split(" #")[0].strip().strip('"').strip("'")
            break
    for k in cfg:  # environment wins
        if k in os.environ:
            cfg[k] = os.environ[k]
    return cfg
