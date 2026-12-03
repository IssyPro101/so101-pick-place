"""Find coloured objects with the fixed overview camera and turn their pixels into table positions.

Pixels map to the gripper's xy at grasp height by an affine fit taught with `cap calibrate`. Because the fit is taught on
real grasps it also absorbs the object height and the detector's bias towards an object's front face, so objects of a
very different height from the taught one will be off by more.
"""
import json
import time
from dataclasses import dataclass

import cv2
import numpy as np

from .config import CALIB_DIR

# HSV (OpenCV: H 0-179). Starting points for matte, saturated objects under steady light: tune with `python -m cap colours`
# and override any of them in calib/colours.json as {"red": [[[0,110,60],[10,255,255]], ...], ...}.
COLOURS = {
    "red": [((0, 110, 60), (10, 255, 255)), ((170, 110, 60), (180, 255, 255))],
    "orange": [((10, 120, 80), (20, 255, 255))],
    "yellow": [((20, 100, 100), (35, 255, 255))],
    "green": [((40, 60, 50), (85, 255, 255))],
    "blue": [((95, 100, 50), (130, 255, 255))],
}


def colour_ranges():
    r = dict(COLOURS)
    f = CALIB_DIR / "colours.json"
    if f.exists():
        r.update({k: [tuple(map(tuple, rng)) for rng in v] for k, v in json.load(open(f)).items()})
    return r


@dataclass(frozen=True)
class Obj:
    colour: str
    x: float
    y: float


class Camera:
    def __init__(self, source, width, height, fps):
        src = int(source) if str(source).isdigit() else source
        self.cap = cv2.VideoCapture(src)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)
        if not self.cap.isOpened():
            raise SystemExit(f"Cannot open camera {source}. Another program (teleop viewer, browser) may hold it.")

    def grab(self, n=10):
        for _ in range(n):  # the first frames are stale or badly exposed
            ok, frame = self.cap.read()
            time.sleep(0.03)
        if not ok:
            raise RuntimeError("camera read failed")
        return frame

    def close(self):
        self.cap.release()


def blobs(frame, colour, min_area=150):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = np.zeros(hsv.shape[:2], np.uint8)
    for lo, hi in colour_ranges()[colour]:
        mask |= cv2.inRange(hsv, np.array(lo), np.array(hi))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in sorted(contours, key=cv2.contourArea, reverse=True):
        if cv2.contourArea(c) < min_area:
            break
        x, y, w, h = cv2.boundingRect(c)
        if x == 0 or y == 0 or x + w >= frame.shape[1] or y + h >= frame.shape[0]:
            continue  # cut off by the frame edge: a sleeve or a hand, not an object on the table
        m = cv2.moments(c)
        out.append({"px": (m["m10"] / m["m00"], m["m01"] / m["m00"]), "area": cv2.contourArea(c), "contour": c})
    return out


class Vision:
    def __init__(self, camera, calib):
        self.cam = camera
        self.A = np.array(calib["A"])

    def to_table(self, px):
        return np.r_[px[0], px[1], 1.0] @ self.A

    def find(self, colour):
        if colour not in colour_ranges():
            raise ValueError(f"unknown colour {colour!r}; known: {', '.join(colour_ranges())}")
        found = [Obj(colour, *map(float, self.to_table(b["px"]))) for b in blobs(self.cam.grab(), colour)]
        return sorted(found, key=lambda o: np.hypot(o.x, o.y))

    def close(self):
        self.cam.close()


class SimWorld:
    """Fake objects on the table, for running programs with no hardware. They follow the gripper when grabbed."""

    def __init__(self, objects):  # {"red": [(x, y), ...]}
        self.objs = [[c, x, y] for c, pts in objects.items() for x, y in pts]
        self.held = None

    def grab(self, tip, z_grasp, tol=0.025):
        if self.held is None and tip[2] <= z_grasp + 0.012:
            near = [o for o in self.objs if np.hypot(o[1] - tip[0], o[2] - tip[1]) < tol]
            if near:
                self.held = min(near, key=lambda o: np.hypot(o[1] - tip[0], o[2] - tip[1]))

    def release(self, tip):
        if self.held is not None:
            self.held[1], self.held[2] = float(tip[0]), float(tip[1])
            self.held = None


class SimVision:
    def __init__(self, world, arm_ref):
        self.world, self.arm = world, arm_ref

    def find(self, colour):
        if colour not in colour_ranges():
            raise ValueError(f"unknown colour {colour!r}; known: {', '.join(colour_ranges())}")
        found = [Obj(colour, o[1], o[2]) for o in self.world.objs if o[0] == colour and o is not self.world.held]
        return sorted(found, key=lambda o: np.hypot(o.x, o.y))

    def close(self):
        pass
