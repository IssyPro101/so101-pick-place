# Code as policy

Instead of training a network, a language model writes a short Python program from a sentence, and the program calls a small robot API: look for coloured objects, pick, place. The idea is from [Code as Policies](https://code-as-policies.github.io/) (Liang et al., 2022). Everything lives in `cap/`; run it with `scripts/10_cap.sh` (or `python -m cap`).

```
"put the red block in the bowl"
        │  Claude writes a program against the API below      (cap/prompt.py builds the prompt)
        ▼
def main(): home(); reds = find("red"); ... pick(...); place(...)
        │  checked before anything moves                       (cap/check.py)
        ▼
runs: camera → colour blobs → table xy → IK → joint moves     (cap/vision.py, kin.py, arm.py)
```

## Setup (once)

1. Everything in the main README up to calibrating the follower (`scripts/00_doctor.sh` green) and `pip install "lerobot[feetech,kinematics]==0.6.0" anthropic`.
2. `scripts/10a_fetch_urdf.sh`: the SO-101 URDF for kinematics.
3. **Fix the overview camera** looking down at the table (clamp it: moving it means calibrating again) and check the objects are seen: `scripts/10_cap.sh colours` writes `outputs/colours.png` with each found object outlined. Use saturated, matte, different-coloured objects. Tune a colour by writing `calib/colours.json`, e.g. `{"green": [[[40, 60, 50], [85, 255, 255]]]}` (OpenCV HSV, hue 0 to 179).
4. `scripts/10_cap.sh calibrate`, or the arm-only way: first run `calibrate` once for the rest pose and grasp height, then `python cap/tools/autocal.py outputs/autocal` (the arm sweeps the table and watches itself in the camera; it only works where the camera can see the arm, and prints how many points were usable). Check the grasp offset with `python cap/tools/search_offset.py outputs/search` (edit its offset list; it stops at the first offset that holds the block). Hand-guided:  The arm goes limp (**hold it**). It asks you to fold the arm to the rest pose it should park in, then six times: put the object at a new spot spread over your whole working area, then hand-guide the gripper down around it and close the jaws on it. That teaches the pixel → table map, the grasp height and the gripper's reading on the object. It prints a leave-one-out error: aim for under about 10 mm; over 15 mm is too loose to grasp.

## Using it

```bash
scripts/10_cap.sh run programs/example_pick_and_place.py --sim       # fake arm + objects, no hardware
scripts/10_cap.sh run programs/example_pick_and_place.py --dry-run   # real camera, pretend arm: see what it would do
scripts/10_cap.sh run programs/example_pick_and_place.py             # the real arm (asks first)
scripts/10_cap.sh ask "pick up each red block and put it in the bowl by the green block"
scripts/10_cap.sh gen "..."       # only write the program (programs/generated/), read it, run it later
scripts/10_cap.sh prompt "..."    # print the full prompt: paste into any chat model, save its code, `run` it
```

Run a new program with `--dry-run` first. `ask` shows the program and asks before moving the real arm; `--yes` skips that.

## What a program can call

Defined in `cap/api.py`, and its docstrings are exactly what the model is shown: `home()`, `find(colour)`, `pick(x, y)`, `place(x, y, height)`, `open_gripper()`, `close_gripper()`, `holding()`, `wait(s)`, `say(msg)`, and `math`. Positions are metres in the robot base frame (x forward, y left, z up). To give the model a new ability, add a function there and its name to `PUBLIC`; the prompt rebuilds itself.

## What keeps it from going wrong

- **The checker** (`cap/check.py`) rejects a program before the arm moves if it imports anything, touches `_private` attributes, calls `open`/`eval`/`exec`, uses a name that does not exist (a typo), or has no `main()`. If the model writes a bad program, it is shown the error and asked once more. This guards against mistakes, **not** against a hostile program: read what it will run, as it runs on your computer.
- **Workspace and floor:** a target outside 0.10 to 0.30 m from the base, below the height you grasped at, or outside the arm's reach (inverse kinematics does not hit it within 6 mm) raises an error instead of moving. A move whose straight joint-space path would dip below the floor is refused. Change the radius limits with `"workspace": {"r_min": ..., "r_max": ..., "z_max": ...}` in `calib/calib.json`.
- **Speed:** joint speed is capped at 30 °/s (20 °/s on the final descent), and the follower is limited to `MAX_STEP` degrees per tick.
- **Time limit:** 180 s by default (`--max-seconds`).
- **Always parks:** at the end, on an error, on Ctrl+C or on the time limit, the arm folds to the rest pose you taught and torque is released. Hold the arm's weight in mind: it goes limp at rest.

## Limits, so you are not surprised

- **Perception is colour only**, from one fixed camera, so two objects of the same colour are told apart only by position, and anything the same colour as the background is invisible. The arm hides objects from the camera, which is why programs call `home()` before `find()`.
- **The pixel → table map is an affine fit taught with one object.** It absorbs that object's height, so objects much taller or shorter than the one you taught with will be off by more. Calibrate with something like what you will pick.
- **Top-down grasps only**, with the wrist roll fixed: fine for cubes, cylinders and balls, wrong for long thin things that need aligning.
- **`holding()` is a heuristic** on the gripper's reading after closing: neither fully shut (3 or less) nor open. A very thin object (under about 3 on the 0 to 100 scale) reads as empty. Don't leave the gripper clamped while waiting: its servo heats and can trip its current protection.
- **No collision avoidance** other than the floor: a program that carries something through another object will push it. Keep the table clear of anything you did not tell it about.
- **Status: experimental, shown working on ONE SO-101 only (3 Dec 2026).** On that arm, with the overview camera calibrated by `cap/tools/autocal.py` (leave-one-out 5.6 mm over a small patch of table), `programs/example_pick_to_spot.py` found a 25 mm blue block with the camera, picked it (`holding()` True, gripper stalling on the block at about 13) and carried it 6 cm sideways. The grasp succeeded on the first attempt after the offset was corrected and again in the full program, and the arm parked cleanly. **Not shown:** a success rate (it is two grasps, not a trial set), the place landing accurately (it went outside the camera's view), other objects, other positions, or another arm.
- **Why it first missed (so you don't repeat it):** a camera sees the *gripper*, not the grasp point. When the arm taught itself where it was, the gripper was open and the point the camera tracked was the open moving jaw's tip, about 9 cm from the grasp point, so the block was lined up with the wrong end and the jaws closed on air. `grasp_offset` in `calib/calib.json` moves the grasp point back along the jaw axis; `-0.09` m is right for a gripper reading of 60 (`GRIPPER_OPEN`). If you calibrate by hand-guiding the jaws around the block (`python -m cap calibrate`), the offset is already built into the taught points: set it to 0.
- **Camera placement decides accuracy.** A fixed camera looking down at the table is what this is built for. Using the wrist camera parked at the rest pose works mechanically (it is stationary there) but sees the table at a steep angle and only a small patch: with six spots in that patch the leave-one-out error was about 32 mm, far too loose for a 60-unit gripper opening and a 25 mm block. Check the `leave-one-out` line that `calibrate` prints: if it is over 15 mm, move or aim the camera (or spread the spots wider) and redo it, rather than trying to pick.
- **Tuned constants are starting points,** not measurements for your arm: the 0.10 to 0.30 m radius, the 6 mm reach tolerance, the 7 cm hover height, and the colour HSV ranges.

## Adding to it

- A new skill, for example `push(x, y, dx, dy)` or `stack(x, y)`: write it in `cap/api.py` using `_ctx["arm"].move_xyz(...)`, add it to `PUBLIC`.
- Better perception (a detector or a vision-language model instead of colour): replace `Vision.find` in `cap/vision.py`; it only has to return a list of `Obj(colour, x, y)` in table metres.
- Another instruction style: edit `RULES` in `cap/prompt.py`.
