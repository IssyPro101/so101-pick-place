# Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `Permission denied: /dev/ttyACM0` | Linux: `sudo usermod -aG dialout $USER`, log out and in. |
| Follower moves, but the *leader* twitches or vice versa | Ports swapped. `/dev/ttyACM0/1` can swap between sessions. Put the `/dev/serial/by-id/...` paths in `config.env`. |
| `Motor 'x' was not found` / `Missing motor IDs` | Servo ids not set (run `02a_setup_motors.sh`), a loose daisy-chain cable, or the follower's 12 V supply is off. Reseat every cable along the chain. |
| `Failed to open camera` / camera frames black | Another program holds it (the Rerun viewer from `04_teleop.sh`, a browser tab, `lerobot-find-cameras`). One program per camera. |
| Wrong camera in the dataset | `/dev/videoN` renumbered after a replug. Use `/dev/v4l/by-id/...-video-index0` paths. Each camera shows up as two video nodes; use `index0`. |
| Calibration error or arm pose far off after teleop starts | Recalibrate **both** arms with the same ids as in `config.env`. Calibration is per id: a different id means no calibration found. |
| Follower jerky or lagging | USB bandwidth: put the cameras on different USB controllers, lower `CAM_WIDTH/HEIGHT`, or lower `FPS`. A hub shared by two cameras and a serial adapter is the usual culprit. |
| Gripper stalls or gets hot | Don't hold it clamped for long, and never leave a squeeze commanded while waiting. Release torque (`Esc` / Ctrl+C) and let it cool. |
| Arm stays stiff after a crash | Ctrl+C or an exception can leave torque on. Run `scripts/04_teleop.sh` and exit cleanly, or unplug the follower's power. |
| `lerobot-train` runs out of GPU memory | Lower `BATCH`, e.g. `BATCH=4 scripts/08_train.sh act`. |
| Policy moves but misses | Almost always data: scene changed since recording, too few start positions, or camera moved. See `docs/data-collection.md`. |
| `ffmpeg` / `torchcodec` errors during record or train | Install ffmpeg in the same conda env (`conda install ffmpeg -c conda-forge`) and re-run. |
| Policy rollout complains about missing camera keys | The camera names in `config.env` (`camera1`, `camera2`) must be the same as the ones the dataset was recorded with. |

Still stuck: `lerobot-<command> --help` for the version you installed, and the [LeRobot SO-101 guide](https://huggingface.co/docs/lerobot/so101).
