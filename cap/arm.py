"""The SO-101 as a handful of safe motion primitives, on hardware or in a kinematic sim."""
import time

import numpy as np

from .kin import ARM, JOINTS, Kin, limits_from_calibration


class CapError(RuntimeError):
    """The arm refused or could not do what was asked (unreachable, below the table, out of the workspace, time limit)."""


class RealBackend:
    realtime = True

    def __init__(self, cfg):
        from lerobot.robots.so_follower import SO101Follower
        from lerobot.robots.so_follower.config_so_follower import SO101FollowerConfig

        self.robot = SO101Follower(SO101FollowerConfig(
            port=cfg["FOLLOWER_PORT"], id=cfg["FOLLOWER_ID"], cameras={}, max_relative_target=float(cfg["MAX_STEP"])))

    def connect(self):
        self.robot.connect()  # torque on, holding the pose it is in

    def read(self):
        obs = self.robot.get_observation()
        return {j: float(obs[f"{j}.pos"]) for j in JOINTS}

    def write(self, q):
        self.robot.send_action({f"{j}.pos": float(q[j]) for j in JOINTS})

    def close(self):
        try:
            self.robot.disconnect()  # releases torque
        except RuntimeError as e:
            print(f"WARNING: torque release failed ({e}). Power-cycle the follower before touching the arm.")


class SimBackend:
    """No hardware: joints are whatever was last commanded. `world` (optional) moves fake objects with the gripper."""
    realtime = False

    def __init__(self, start, world=None):
        self.q = dict(start)
        self.world = world

    def connect(self):
        pass

    def read(self):
        return dict(self.q)

    def write(self, q):
        self.q = dict(q)

    def close(self):
        pass


class Arm:
    def __init__(self, backend, calib, cfg, sim=False):
        self.b = backend
        self.cal = calib
        self.sim = sim
        self.kin = Kin(None if sim else limits_from_calibration(cfg["FOLLOWER_ID"]))
        self.hz = float(cfg["FPS"])
        self.grip_open = float(cfg["GRIPPER_OPEN"])
        self.z_grasp = calib["z_grasp"]
        self.z_floor = self.z_grasp - 0.01          # the tip never goes more than 1 cm below the height it grasped at
        ws = {"r_min": 0.10, "r_max": 0.30, "z_max": 0.25, **calib.get("workspace", {})}
        self.ws = ws
        self.speed = 30.0                            # deg/s for ordinary moves
        self.rest = calib["rest"]

    # ---- state
    def q(self):
        return self.b.read()

    def tip(self):
        return self.kin.fk(self.q())[0]

    # ---- motion
    def _go(self, goal, speed=None, settle=1.5, floor=None):
        speed = speed or self.speed
        start = self.q()
        goal = {**start, **goal}
        if self.kin.path_min_z(start, goal) < (self.z_floor if floor is None else floor):
            raise CapError("that move would swing the tip below the table; go via a higher point")
        span = max(abs(goal[j] - start[j]) for j in JOINTS)
        steps = max(int(span / speed * self.hz), 1)
        for i in range(1, steps + 1):
            t = time.perf_counter()
            s = i / steps
            self.b.write({j: start[j] + (goal[j] - start[j]) * s for j in JOINTS})
            if self.b.realtime:
                time.sleep(max(1 / self.hz - (time.perf_counter() - t), 0))
        t0 = time.perf_counter()
        while self.b.realtime and time.perf_counter() - t0 < settle:
            if max(abs(self.q()[j] - goal[j]) for j in ARM) < 2.0:
                break
            time.sleep(0.05)

    def move_xyz(self, x, y, z, speed=None):
        r = float(np.hypot(x, y))
        if not (self.ws["r_min"] <= r <= self.ws["r_max"]):
            raise CapError(f"({x:.3f}, {y:.3f}) is {r:.2f} m from the base; the workspace is {self.ws['r_min']}-{self.ws['r_max']} m")
        if not (self.z_floor <= z <= self.ws["z_max"]):
            raise CapError(f"z={z:.3f} is outside {self.z_floor:.3f}..{self.ws['z_max']} m")
        want = np.array([x, y, z])
        off, side = self.cal.get("grasp_offset", 0.0), self.cal.get("grasp_side", 0.0)
        q, err = self.kin.ik(want, self.q())
        if off or side:  # (x, y) is where the OBJECT is: the tracked tip sits `off` behind it along the jaw axis, `side` to one side
            for _ in range(2):
                tgt = want - np.r_[off * self.kin.jaw_axis(q) + side * self.kin.side_axis(q), 0.0]
                q, err = self.kin.ik(tgt, q)
        if err > 0.006:
            raise CapError(f"({x:.3f}, {y:.3f}, {z:.3f}) is out of the arm's reach (IK error {err * 1000:.0f} mm)")
        self._go(q, speed)

    def set_gripper(self, v, timeout=1.5):
        """Move the gripper and wait until it arrives or stalls (on an object, or at its end stop)."""
        v = float(v)
        self._go({"gripper": v}, speed=60, settle=0)
        if not self.b.realtime:
            return
        t0, last, t_move = time.perf_counter(), None, time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            g = self.q()["gripper"]
            if abs(g - v) < 2.0:
                break
            if last is None or abs(g - last) > 0.3:
                t_move = time.perf_counter()
            elif time.perf_counter() - t_move > 0.3:
                break  # stalled
            last = g
            time.sleep(0.05)

    def _rest_floor(self):
        """Going to rest is always allowed to dip as low as the rest pose itself (which you taught by hand)."""
        return min(self.z_floor, float(self.kin.fk(self.rest)[0][2]) - 0.002)

    def home(self):
        self._go(self.rest, floor=self._rest_floor())

    def close(self):
        """Fold to rest, then release torque. Always called at the end of a run, even after an error."""
        try:
            self._go(self.rest, floor=self._rest_floor())
        finally:
            self.b.close()

    # ---- grasping
    def grip_close_cmd(self):
        return 0.0  # fully closed: with nothing in the jaws they run to the end stop, with an object they stall on it

    def holding(self):
        """Closed on something: the jaws are neither open nor all the way shut."""
        g = self.q()["gripper"]
        return bool(3.0 < g < self.grip_open - 10.0)

    def open_gripper(self):
        self.set_gripper(self.grip_open)
        w = getattr(self.b, "world", None)
        if w:
            w.release(self.tip())

    def close_gripper(self):
        self.set_gripper(self.grip_close_cmd())
        w = getattr(self.b, "world", None)
        if w:
            w.grab(self.tip(), self.z_grasp)
            # sim jaws stop on the object (reading = the width taught at calibration) or close right up on nothing
            self.b.q["gripper"] = self.cal.get("grip_contact", 10.0) if w.held is not None else 0.0
