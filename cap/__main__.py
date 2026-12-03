"""python -m cap <command>. See README → Code as policy."""
import argparse
import json
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

from . import api, config
from .arm import Arm, CapError, RealBackend, SimBackend
from .check import check, namespace
from .config import CALIB_DIR, OUT_DIR, ROOT
from .prompt import extract_code, system_prompt
from .vision import Camera, SimVision, SimWorld, Vision

SIM_CALIB = {"A": [[0.0005, 0], [0, -0.0005], [0.0, 0.0]], "z_grasp": -0.012, "grip_contact": 10.0,
             "rest": {"shoulder_pan": 0.0, "shoulder_lift": -100.0, "elbow_flex": 96.0, "wrist_flex": 66.0,
                      "wrist_roll": 0.0, "gripper": 0.0}}


def load_calib(allow_missing):
    f = CALIB_DIR / "calib.json"
    if f.exists():
        return json.load(open(f))
    if allow_missing:
        return SIM_CALIB
    raise SystemExit("No calib/calib.json. Run:  python -m cap calibrate")


def parse_objects(items):
    out = {}
    for it in items or []:
        colour, xy = it.split("=")
        x, y = map(float, xy.split(","))
        out.setdefault(colour, []).append((x, y))
    return out


def generate(instruction, cfg, log=print):
    try:
        import anthropic
    except ImportError:
        raise SystemExit("pip install anthropic, and set ANTHROPIC_API_KEY.  Or use `python -m cap prompt` and paste it into any chat model.")
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": instruction}]
    for attempt in range(2):
        r = client.messages.create(model=cfg["CAP_MODEL"], max_tokens=2000, system=system_prompt(), messages=messages)
        text = "".join(b.text for b in r.content if b.type == "text")
        try:
            code = extract_code(text)
            check(code)
            return code
        except ValueError as e:
            log(f"program rejected ({e}); asking once more")
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"That program was rejected: {e}\nReply with the corrected program only."}]
    raise SystemExit(f"The model could not produce a valid program: {e}")


def save_program(code, instruction):
    d = ROOT / "programs" / "generated"
    d.mkdir(parents=True, exist_ok=True)
    slug = "".join(c if c.isalnum() else "_" for c in instruction.lower())[:40].strip("_")
    f = d / f"{datetime.now():%Y%m%d_%H%M%S}_{slug}.py"
    f.write_text(f"# instruction: {instruction}\n{code}")
    return f


def run_program(path, args, cfg):
    code = Path(path).read_text()
    try:
        tree = check(code)  # nothing moves if this raises
    except ValueError as e:
        print(f"REJECTED, nothing moved:\n{e}")
        return 1
    sim = args.sim
    calib = load_calib(allow_missing=sim)
    if sim:
        world = SimWorld(parse_objects(args.objects) or {"red": [(0.20, 0.06)], "green": [(0.17, -0.08)]})
        backend = SimBackend(calib["rest"], world)
        arm = Arm(backend, calib, cfg, sim=True)
        vision = SimVision(world, arm)
    else:
        cam = Camera(cfg["CAMERA1"], int(cfg["CAM_WIDTH"]), int(cfg["CAM_HEIGHT"]), int(cfg["FPS"]))
        vision = Vision(cam, calib)
        if args.dry_run:
            arm = Arm(SimBackend(calib["rest"]), calib, cfg, sim=True)   # real camera, pretend arm
        else:
            if not args.yes and input("\nRun this on the real arm? Keep a hand near Ctrl+C. [y/N] ").lower() != "y":
                raise SystemExit("not run")
            backend = RealBackend(cfg)
            backend.connect()
            arm = Arm(backend, calib, cfg)
    api.bind(arm, vision, log=lambda m: print(f"  [{time.strftime('%H:%M:%S')}] {m}"))

    def timeout(*_):
        raise CapError(f"time limit of {args.max_seconds}s reached")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(args.max_seconds)
    ns = namespace()
    try:
        exec(compile(tree, str(path), "exec"), ns)
        ns["main"]()
        print("program finished")
    except (CapError, ValueError) as e:
        print(f"STOPPED: {e}")
        return 1
    finally:
        signal.alarm(0)
        arm.close()       # fold to rest and release torque, whatever happened
        vision.close()
    return 0


def main():
    cfg = config.load()
    ap = argparse.ArgumentParser(prog="python -m cap", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrate", help="teach pixel -> table with a few hand-guided grasps (arm limp)")
    c.add_argument("--points", type=int, default=6)
    c.add_argument("--colour", default="green")
    sub.add_parser("colours", help="show what each colour finder sees in the camera; saves outputs/colours.png")
    p = sub.add_parser("prompt", help="print the full prompt, to paste into any chat model")
    p.add_argument("instruction", nargs="?", default="<your instruction here>")
    g = sub.add_parser("gen", help="have Claude write a program and save it in programs/generated/")
    g.add_argument("instruction")
    for name, h in (("run", "check and run a saved program"), ("ask", "gen, show, confirm, run")):
        r = sub.add_parser(name, help=h)
        r.add_argument("file" if name == "run" else "instruction")
        r.add_argument("--sim", action="store_true", help="no hardware: fake arm and fake objects")
        r.add_argument("--objects", nargs="*", metavar="COLOUR=X,Y", help="sim only, e.g. red=0.20,0.05 green=0.15,-0.10")
        r.add_argument("--dry-run", action="store_true", help="real camera, pretend arm: nothing moves")
        r.add_argument("--yes", action="store_true", help="skip the confirm before moving the real arm")
        r.add_argument("--max-seconds", type=int, default=180)
    a = ap.parse_args()

    if a.cmd == "calibrate":
        from .calibrate import calibrate
        calibrate(cfg, a.points, a.colour)
    elif a.cmd == "colours":
        import cv2
        from .vision import blobs, colour_ranges
        cam = Camera(cfg["CAMERA1"], int(cfg["CAM_WIDTH"]), int(cfg["CAM_HEIGHT"]), int(cfg["FPS"]))
        frame = cam.grab()
        cam.close()
        for name in colour_ranges():
            found = blobs(frame, name)
            print(f"{name:7s} {len(found)} object(s)" + (f", areas {[int(b['area']) for b in found]} px" if found else ""))
            for b in found:
                cv2.drawContours(frame, [b["contour"]], -1, (255, 255, 255), 2)
                cv2.putText(frame, name, tuple(int(v) for v in b["px"]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        OUT_DIR.mkdir(exist_ok=True)
        cv2.imwrite(str(OUT_DIR / "colours.png"), frame)
        print("saved outputs/colours.png. If an object is missed or the table is picked up, tune calib/colours.json (see README).")
    elif a.cmd == "prompt":
        print(f"=== SYSTEM PROMPT ===\n{system_prompt()}\n=== USER MESSAGE ===\n{a.instruction}")
    elif a.cmd == "gen":
        code = generate(a.instruction, cfg)
        f = save_program(code, a.instruction)
        print(code, f"\nsaved {f.relative_to(ROOT)}")
    elif a.cmd == "run":
        sys.exit(run_program(a.file, a, cfg))
    elif a.cmd == "ask":
        code = generate(a.instruction, cfg)
        f = save_program(code, a.instruction)
        print(f"--- {f.relative_to(ROOT)} ---\n{code}---")
        sys.exit(run_program(f, a, cfg))


if __name__ == "__main__":
    main()
