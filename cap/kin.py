"""SO-101 forward and inverse kinematics from TheRobotStudio's URDF, through lerobot's placo wrapper.

Joint angles are lerobot's degrees (use_degrees=True: 0 is the middle of each joint's calibrated range), the convention
the URDF's "new calib" model is built for. Positions are metres in the robot base frame: x forward, y left, z up.
"""
import json
import os

import numpy as np
from scipy.optimize import least_squares

from .config import URDF

ARM = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll"]
JOINTS = ARM + ["gripper"]
DOWN = np.array([0.0, 0.0, -1.0])
# used when there is no calibration file to read the real limits from (sim only)
SIM_LIMITS = {"shoulder_pan": (-110, 110), "shoulder_lift": (-100, 100), "elbow_flex": (-97, 97),
              "wrist_flex": (-95, 95), "wrist_roll": (-150, 150)}


def limits_from_calibration(follower_id):
    """The follower's own calibrated joint ranges, in degrees, pulled in by 3 degrees."""
    path = os.path.expanduser(f"~/.cache/huggingface/lerobot/calibration/robots/so_follower/{follower_id}.json")
    cal = json.load(open(path))
    lims = {}
    for j in ARM:
        mid = (cal[j]["range_min"] + cal[j]["range_max"]) / 2
        lo, hi = [(cal[j][k] - mid) * 360 / 4095 for k in ("range_min", "range_max")]
        lims[j] = (lo + 3, hi - 3)
    return lims


class Kin:
    def __init__(self, limits=None):
        from lerobot.model.kinematics import RobotKinematics

        if not URDF.exists():
            raise SystemExit("SO-101 URDF missing. Run scripts/10a_fetch_urdf.sh first.")
        self.kin = RobotKinematics(str(URDF), "gripper_frame_link", ARM)
        self.lims = limits or SIM_LIMITS

    def fk(self, q):
        """Tip position (3,) and approach axis (3,) for joint dict q (degrees)."""
        T = self.kin.forward_kinematics(np.asarray([q[j] for j in ARM], float))
        return T[:3, 3].copy(), T[:3, 2].copy()

    def ik(self, target, seed, down=DOWN):
        """Joints that put the tip at `target` with the gripper pointing down, wrist_roll held at the seed's value.
        Returns (q, position_error_m). The error is the honest reach check: a target the arm cannot reach comes back large."""
        roll = seed["wrist_roll"]
        free = ARM[:4]

        def res(x):
            p, z = self.fk(dict(zip(free, x), wrist_roll=roll))
            return np.concatenate([(p - target) / 0.002, (z - down) / 0.1])  # 2 mm weighs like 0.1 of axis error

        lo = [self.lims[j][0] for j in free]
        hi = [self.lims[j][1] for j in free]
        x0 = np.clip([seed[j] for j in free], lo, hi)
        sol = least_squares(res, x0, bounds=(lo, hi))
        q = dict(zip(free, sol.x), wrist_roll=roll)
        return q, float(np.linalg.norm(self.fk(q)[0] - target))

    def jaw_axis(self, q):
        """Unit vector (x, y) pointing from the tip towards where an object sits between the jaws: the gripper frame's -x,
        which the fixed jaw's tip (the frame origin) is behind. It turns with shoulder_pan and wrist_roll."""
        T = self.kin.forward_kinematics(np.asarray([q[j] for j in ARM], float))
        v = -T[:2, 0]
        return v / np.linalg.norm(v)

    def side_axis(self, q):
        """Unit vector (x, y) across the jaws' line of approach, 90 degrees counter-clockwise from jaw_axis."""
        j = self.jaw_axis(q)
        return np.array([-j[1], j[0]])

    def path_min_z(self, qa, qb, n=25):
        """Lowest tip height along a straight joint-space move from qa to qb."""
        return min(self.fk({j: qa[j] + (qb[j] - qa[j]) * s for j in ARM})[0][2] for s in np.linspace(0, 1, n))
