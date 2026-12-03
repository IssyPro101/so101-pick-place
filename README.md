# so101-pick-place

Everything needed to get a pair of **SO-101** arms (leader + follower, [LeRobot](https://github.com/huggingface/lerobot)) from the box to a **learned pick-and-place policy**: install, ports, calibration, cameras, teleoperation, recording demonstrations, training, running the policy.

It is a thin set of scripts around the standard `lerobot-*` commands, with one `config.env` so you set your ports, cameras and task once. It is not specific to any object or task: change `TASK` and record new demonstrations.

**Checked against:** LeRobot **0.6.0**, Python 3.12, Linux. The scripts' commands were dry-run against that version's CLI flags (`DRY=1`); the follower arm, gripper and cameras were exercised on a real SO-101 with these scripts' settings, but the leader-arm scripts (teleop, record) and training were only dry-run, so if a flag has moved in your version, `lerobot-<cmd> --help` is the truth. macOS should work (use `/dev/tty.usbmodem*` ports, `DEVICE=mps`); Windows is untested.

## What you need

- SO-101 **leader** and **follower** arms, each with its own USB cable and 5 V (leader) / 12 V (follower) supply, as per the kit. **Never mix the two supplies**: the follower's servos are 12 V.
- 1 to 2 USB cameras (a fixed overview, optionally the wrist cam from the kit)
- A computer with an NVIDIA GPU (or Apple silicon) for training. ACT trains in about half an hour on a 16 GB card.
- Both arms **clamped to the table**.

## macOS

It should work on a Mac (LeRobot supports it), with these differences. **Not tested on a Mac:** it was only run on Linux.

- Skip the `dialout` line. USB serial ports need no permission setup, but macOS asks the terminal for **Camera** access the first time (System Settings → Privacy & Security), and recording's keyboard shortcuts may need **Accessibility** access for your terminal.
- Ports look like `/dev/tty.usbmodemXXXX` (there is no `/dev/serial/by-id`). `scripts/01_find_ports.sh` lists them. Use the same path every time, and plug the arms in the same order.
- Cameras have no `/dev/video*` or `/dev/v4l/by-id`: set `CAMERA1=0`, `CAMERA2=1` and check which is which with `scripts/03_find_cameras.sh`. Indexes can change when you plug or unplug a camera.
- Set `DEVICE=mps` in `config.env`. ACT is the one to try; SmolVLA on `mps` is untested. Training on a Mac is much slower than on an NVIDIA GPU: try a few hundred steps to confirm it runs before committing to a full run.
- The `v4l2-ctl` exposure tip in the docs is Linux-only. `brew install ffmpeg` (or the conda line) provides ffmpeg.
- The scripts work with macOS's old default bash 3.2.

## The path

```bash
# 1. Install (once)
conda create -n lerobot python=3.12 -y && conda activate lerobot
conda install ffmpeg -c conda-forge -y
pip install "lerobot[feetech]==0.6.0"
# Linux only: allow serial access, then log out and back in
sudo usermod -aG dialout $USER

# 2. Configure
cp config.env.example config.env        # then edit ports, cameras, TASK

# 3. Hardware bring-up (once per arm / camera set)
scripts/01_find_ports.sh                # which USB port is which arm
scripts/02a_setup_motors.sh follower    # ONLY for freshly built arms with unset servo ids
scripts/02_calibrate.sh follower
scripts/02_calibrate.sh leader
scripts/03_find_cameras.sh              # see which camera is which
scripts/00_doctor.sh                    # everything green?

# 4. Teleoperate until it feels natural
MAX_STEP=10 scripts/04_teleop.sh

# 5. Collect demonstrations
scripts/05_record.sh
scripts/06_review.sh 0                  # look at episodes, drop the bad ones

# 6. Train and run
scripts/08_train.sh act
MAX_STEP=10 scripts/09_rollout.sh outputs/train/act_so101-pick-place/checkpoints/last/pretrained_model
```

Every script accepts `DRY=1` to print the exact `lerobot-*` command instead of running it, and passes extra arguments through, e.g. `scripts/05_record.sh --dataset.num_episodes=5`.

## Scripts

| Script | What it does |
|---|---|
| `00_doctor.sh` | Checks install, permissions, ports, cameras, calibration, GPU. Moves nothing. |
| `01_find_ports.sh` | Lists stable USB paths and runs `lerobot-find-port` |
| `02a_setup_motors.sh` | Writes servo ids on a new arm (skip if your servos came set up) |
| `02_calibrate.sh` | Calibrates `follower` or `leader` |
| `03_find_cameras.sh` | Lists cameras and saves a test frame from each |
| `04_teleop.sh` | Leader drives follower, cameras shown in Rerun |
| `05_record.sh` | Records demonstrations (`RESUME=1` to add more) |
| `06_review.sh` | Plays an episode back in Rerun |
| `07_replay.sh` | Replays an episode's actions on the follower |
| `08_train.sh` | Trains `act` or `smolvla` |
| `09_rollout.sh` | Runs a checkpoint on the arm |

## Which policy

- **ACT** is the default. Small, trains from scratch in under an hour, one task per model, and the usual first thing to try. Aim for **50 good episodes** to start; LeRobot's own docs suggest about 50 for SmolVLA too.
- **SmolVLA** fine-tunes a pretrained 450M base and reads the `TASK` sentence, so it can in principle share one model across tasks. Training takes hours rather than minutes, and its rollout path on the SO-101 is the part we have least evidence for: try ACT first.

## More

- [docs/data-collection.md](docs/data-collection.md): how to record demonstrations that train well
- [docs/troubleshooting.md](docs/troubleshooting.md): ports swapping, cameras busy, jerky motion, torque left on, calibration mismatch
- [docs/safety.md](docs/safety.md): short, read it before the first rollout

## Layout

```
config.env.example   copy to config.env (git-ignored)
scripts/             numbered in the order you use them
docs/                collection guide, troubleshooting, safety
outputs/             created on use: training runs, camera test frames (git-ignored)
```

Datasets are stored by LeRobot under `~/.cache/huggingface/lerobot/<DATASET_ID>` and calibration under `~/.cache/huggingface/lerobot/calibration/`. Nothing is uploaded unless you set `PUSH_TO_HUB=true` and are logged in with `hf auth login`.
