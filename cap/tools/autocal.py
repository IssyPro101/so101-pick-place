"""Self-calibration by watching the gripper. Run from the repo root:  python cap/tools/autocal.py outputs/autocal
Needs calib/calib.json (from `python -m cap calibrate`) for the rest pose and grasp height; it replaces the pixel map (A) and keeps the rest."""
import json, sys, time
import os
import numpy as np, cv2
ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cap import config
from cap.arm import Arm, RealBackend, CapError
from cap.vision import Camera
from cap.calibrate import fit
SP = sys.argv[1]
os.makedirs(SP, exist_ok=True)
cfg = config.load(); cal = json.load(open(str(ROOT / "calib" / "calib.json")))
cam = Camera(cfg["CAMERA1"], 640, 480, 30)

def tip_pixel(frame, bg, margin=20):
    d = cv2.absdiff(frame, bg).max(2)
    m = (d > 40).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2: return None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    if st[k, cv2.CC_STAT_AREA] < 1500: return None
    ys, xs = np.nonzero(lab == k)
    H, W = m.shape
    onb = (xs == 0) | (ys == H - 1) | (xs == W - 1) | (ys == 0)
    if not onb.any(): return None
    entry = np.array([xs[onb].mean(), ys[onb].mean()])
    dist = np.hypot(xs - entry[0], ys - entry[1]); j = int(np.argmax(dist))
    tip = (float(xs[j]), float(ys[j]))
    clipped = tip[0] < margin or tip[1] < margin or tip[0] > W - margin or tip[1] > H - margin
    return None if clipped else tip

b = RealBackend(cfg); b.connect()
arm = Arm(b, cal, cfg)
HOV = arm.z_grasp + 0.05; LOW = arm.z_grasp + 0.012
pts = [(r*np.cos(np.deg2rad(a)), r*np.sin(np.deg2rad(a))) for r in (0.15, 0.18, 0.21, 0.24, 0.27) for a in (-60, -50, -40, -30, -20, -10)]
rec = []
try:
    arm.home(); time.sleep(0.6)
    bg = cam.grab(); cv2.imwrite(f"{SP}/bg.png", bg)
    arm.open_gripper()
    for i, (x, y) in enumerate(pts):
        try:
            arm.move_xyz(x, y, HOV); time.sleep(0.5)
        except CapError as e:
            print(i, "skip:", str(e)[:60]); continue
        f = cam.grab(); tp = tip_pixel(f, bg)
        if tp is None:
            print(i, f"({x:.2f},{y:.2f}) not visible"); continue
        arm.move_xyz(x, y, LOW, speed=20); time.sleep(0.7)
        f = cam.grab(); tp = tip_pixel(f, bg); tip = arm.tip()
        if tp is None:
            print(i, "lost at low"); arm.move_xyz(x, y, HOV); continue
        rec.append({"px": list(tp), "tip": [float(v) for v in tip], "gripper": 0.0})
        g = f.copy(); cv2.circle(g, (int(tp[0]), int(tp[1])), 6, (0, 255, 255), 2); cv2.imwrite(f"{SP}/a{i}.png", g)
        print(i, f"tip px ({tp[0]:.0f},{tp[1]:.0f}) <- table ({tip[0]:.3f},{tip[1]:.3f},{tip[2]:.3f})")
        arm.move_xyz(x, y, HOV)
finally:
    arm.close(); cam.close()
json.dump(rec, open(f"{SP}/rec.json", "w"))
print(len(rec), "points")
if len(rec) >= 10:
    from cap.calibrate import save_auto
    save_auto(rec)
else:
    print("fewer than 10 usable points: the camera sees too little of the arm's workspace. Move or aim it, then run again.")
