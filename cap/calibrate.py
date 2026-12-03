"""Teach the arm where the table is, from a few hand-guided grasps. No arm motion: torque is off throughout."""
import json
import time
from datetime import datetime

import cv2
import numpy as np

from .arm import Arm, RealBackend
from .config import CALIB_DIR, OUT_DIR
from .kin import Kin, limits_from_calibration
from .vision import Camera, blobs


def fit_affine(src, dst):
    return np.linalg.lstsq(np.c_[src, np.ones(len(src))], dst, rcond=None)[0]


def apply(A, px):
    return np.r_[px[0], px[1], 1.0] @ A


def fit(pts):
    src = np.array([p["px"] for p in pts], float)
    dst = np.array([p["tip"][:2] for p in pts], float)
    # Affine, not a homography: a handful of taught spots rarely span the table, and a homography's two perspective
    # terms extrapolate badly off them. Leave-one-out is the honest error (the fit error alone flatters it).
    A = fit_affine(src, dst)
    fit_err = [np.linalg.norm(apply(A, src[i]) - dst[i]) for i in range(len(pts))]
    loo = [np.linalg.norm(apply(fit_affine(np.delete(src, i, 0), np.delete(dst, i, 0)), src[i]) - dst[i]) for i in range(len(pts))]
    return A, fit_err, loo


def hold(b):
    """Torque back on without a lurch: goals are set to where the arm is first (a stale goal would snap it there)."""
    b.write(b.read())
    b.robot.bus.enable_torque()


def calibrate(cfg, n=6, colour="green"):
    kin = Kin(limits_from_calibration(cfg["FOLLOWER_ID"]))
    cam = Camera(cfg["CAMERA1"], int(cfg["CAM_WIDTH"]), int(cfg["CAM_HEIGHT"]), int(cfg["FPS"]))
    b = RealBackend(cfg)
    b.connect()
    b.robot.bus.disable_torque()  # arm goes limp: support it
    (OUT_DIR / "calibrate").mkdir(parents=True, exist_ok=True)
    CALIB_DIR.mkdir(exist_ok=True)
    try:
        print("The arm is limp now: hold it. It only moves on its own to drive itself back to the rest pose between spots.\n")
        input("1. Fold the arm into the rest pose you want it to park in (the camera must see the table from there if "
              "you use the wrist camera), then press Enter. ")
        rest = b.read()
        # permissive floor: the hand-guided poses are on the table by definition; this Arm only drives back to rest
        arm = Arm(b, {"z_grasp": -0.05, "rest": rest}, cfg)
        hold(b)
        pts = []
        while len(pts) < n:
            i = len(pts) + 1
            input(f"\n[{i}/{n}] Put the {colour} object at a NEW spot on the table (spread them over the whole area you "
                  f"will use, near and far, left and right). The arm is holding the rest pose. Press Enter. ")
            frame = cam.grab()
            found = blobs(frame, colour)
            if len(found) != 1:
                cv2.imwrite(str(OUT_DIR / "calibrate" / "rejected.png"), frame)
                print(f"  saw {len(found)} {colour} objects, need exactly 1 (saved outputs/calibrate/rejected.png). "
                      f"Fix the lighting/colour (python -m cap colours) or clear other {colour} things, then try this spot again.")
                continue
            px = found[0]["px"]
            b.robot.bus.disable_torque()
            input("   The arm is limp: hold it. Hand-guide the gripper down onto the object, jaws around it, and close the jaws "
                  "by hand until they touch it. Hold still and press Enter. ")
            q = b.read()
            tip, _ = kin.fk(q)
            pts.append({"px": [float(px[0]), float(px[1])], "tip": [float(v) for v in tip], "gripper": q["gripper"]})
            cv2.circle(frame, (int(px[0]), int(px[1])), 8, (0, 255, 255), 2)
            cv2.imwrite(str(OUT_DIR / "calibrate" / f"point_{i}.png"), frame)
            print(f"   pixel ({px[0]:.0f}, {px[1]:.0f}) -> tip ({tip[0]:.3f}, {tip[1]:.3f}, {tip[2]:.3f}) m, gripper {q['gripper']:.1f}")
            print("   Let go: the arm will drive itself back to the rest pose in 3 seconds.")
            time.sleep(3)
            hold(b)
            arm._go({**rest, "gripper": rest["gripper"]}, speed=25, floor=-0.1)
    finally:
        cam.close()
        b.close()
    A, fit_err, loo = fit(pts)
    cal = {"taught": datetime.now().isoformat(timespec="seconds"), "camera": cfg["CAMERA1"], "colour": colour,
           "A": A.tolist(), "points": pts, "rest": rest,
           "z_grasp": float(np.mean([p["tip"][2] for p in pts])),
           "grip_contact": float(np.mean([p["gripper"] for p in pts])),
           "fit_err_mm": [round(float(e) * 1000, 1) for e in fit_err], "loo_err_mm": [round(float(e) * 1000, 1) for e in loo]}
    (CALIB_DIR / "calib.json").write_text(json.dumps(cal, indent=1))
    print(f"\nFit error {np.mean(fit_err) * 1000:.1f} mm mean. Leave-one-out (the honest number) "
          f"{np.mean(loo) * 1000:.1f} mm mean, {np.max(loo) * 1000:.1f} mm worst.")
    print(f"Grasp height {cal['z_grasp'] * 100:.1f} cm above the base origin, gripper reads {cal['grip_contact']:.1f} on the object.")
    if np.mean(loo) > 0.015:
        print("WARNING: over 15 mm is too loose to grasp reliably. Teach more spots, spread wider, with the camera clamped.")
    print(f"Saved calib/calib.json. Test it with:  python -m cap run programs/example_pick_and_place.py --dry-run")


def save_auto(rec, open_jaw_offset=-0.09, target_loo_mm=6.0, min_points=10):
    """For tools/autocal.py: drop the worst-fitting points until the leave-one-out error is small, then write the pixel map into
    calib/calib.json (keeping its rest pose, grasp height and gripper reading). The tracked point is the open moving jaw's
    tip, so grasp_offset is set to move the grasp point back from it: -0.09 m for a gripper opening of 60 on an SO-101
    (from the arm's CAD, confirmed by a successful grasp on one arm; check it with tools/search_offset.py)."""
    keep = list(range(len(rec)))
    while True:
        A, fe, loo = fit([rec[i] for i in keep])
        if np.mean(loo) * 1000 < target_loo_mm or len(keep) <= min_points:
            break
        keep.pop(int(np.argmax(loo)))
    pts = [rec[i] for i in keep]
    f = CALIB_DIR / "calib.json"
    cal = json.loads(f.read_text())
    cal.update({"taught": datetime.now().isoformat(timespec="seconds"), "method": "auto", "A": A.tolist(), "points": pts,
                "fit_err_mm": [round(float(e) * 1000, 1) for e in fe], "loo_err_mm": [round(float(e) * 1000, 1) for e in loo],
                "valid_px": [min(p["px"][0] for p in pts), min(p["px"][1] for p in pts), max(p["px"][0] for p in pts), max(p["px"][1] for p in pts)],
                "grasp_offset": open_jaw_offset, "grasp_side": 0.0})
    f.write_text(json.dumps(cal, indent=1))
    print(f"kept {len(keep)} of {len(rec)} points, leave-one-out {np.mean(loo) * 1000:.1f} mm mean. Valid only inside pixel box {cal['valid_px']}.")
    return cal
