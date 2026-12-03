"""Finds grasp_offset by trial: close the jaws at a list of offsets from the detected cube and stop at the first that holds it.
Run from the repo root:  python cap/tools/search_offset.py outputs/search   (edit the offset list in the file)"""
import json, sys, time, itertools
import numpy as np, cv2
ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cap import config
from cap.arm import Arm, RealBackend, CapError
from cap.vision import Camera, Vision, blobs
SP = sys.argv[1]
os.makedirs(SP, exist_ok=True)
cfg = config.load(); cal = json.load(open(str(ROOT / "calib" / "calib.json")))
cam = Camera(cfg["CAMERA1"], 640, 480, 30); v = Vision(cam, cal)
b = RealBackend(cfg); b.connect(); arm = Arm(b, cal, cfg)
results = []
try:
    for off, side in [(-0.09, 0.0), (-0.05, 0.0), (-0.10, 0.0), (-0.12, 0.0), (-0.0775, 0.012), (-0.0775, -0.012), (-0.04, 0.0)]:
        arm.cal["grasp_offset"], arm.cal["grasp_side"] = off, side
        arm.home(); time.sleep(0.4)
        bl = blobs(cam.grab(), "blue")
        if len(bl) != 1: print("cube not seen exactly once:", len(bl)); break
        x, y = v.to_table(bl[0]["px"])
        if not (0.14 <= x <= 0.26 and -0.15 <= y <= -0.03): print("cube moved out of calibrated area", x, y); break
        try:
            arm.open_gripper(); arm.move_xyz(x, y, arm.z_grasp + 0.07); arm.move_xyz(x, y, arm.z_grasp, speed=20); time.sleep(0.4)
            arm.close_gripper(); time.sleep(0.4); g = arm.q()["gripper"]
            arm.move_xyz(x, y, arm.z_grasp + 0.07)
        except CapError as e:
            print(off, side, "refused:", e); continue
        held = arm.holding()
        print(f"offset {off:+.3f} side {side:+.3f} -> gripper {g:.1f} after close, holding after lift: {held}")
        results.append((off, side, g, held))
        if held:
            cv2.imwrite(f"{SP}/held.png", cam.grab())
            # put it back down where it was and stop
            arm.move_xyz(x, y, arm.z_grasp + 0.03, speed=20); arm.open_gripper(); arm.move_xyz(x, y, arm.z_grasp + 0.07)
            break
        arm.open_gripper()
finally:
    arm.close(); cam.close()
print(results)
