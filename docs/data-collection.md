# Collecting demonstrations that train well

A policy imitates what it was shown. Most failures trace back to the data, so spend the time here.

## Set the scene before you record

- **Fix the cameras.** Clamp or tape the overview camera and don't move it between episodes or sessions. A policy trained with the camera in one place fails when it is nudged.
- **Fix the lighting.** Same lights, no window sun that changes through the day. Cheap webcams auto-expose badly: check the frames in `scripts/03_find_cameras.sh` and lock exposure if the image is dark or flickers (`v4l2-ctl -d /dev/videoN -c auto_exposure=1,exposure_time_absolute=...`, Linux).
- **Check the gripper can see the object** in the wrist camera, if you use one, at the moment of grasp.
- Use **stable device paths** for cameras and ports (`/dev/v4l/by-id/...`, `/dev/serial/by-id/...`). `/dev/videoN` numbering changes between replugs, and the swapped camera records the wrong view without any error.

## While recording

- **Vary the start position** of the object within the range you want the policy to handle, and change it between episodes. A policy shown one position learns one position.
- **Be consistent in how you do it**: same approach direction, same grasp, same place motion. Smooth and a bit slow beats fast and varied.
- **Don't pause mid-grasp** or hesitate; the policy copies hesitation.
- Use `Left arrow` to throw away a bad episode immediately instead of dropping it later.
- **Reset the scene properly** during the reset window. The reset period is not recorded.
- Keep `TASK` the same for the whole dataset.
- Short episodes are fine: `EPISODE_TIME_S` only needs to cover the task with a little slack.

## How many

- **Start with about 50.** Record 10, train, see what happens, then decide.
- If the policy fails the same way every time (always misses to the left), add demonstrations aimed at that case rather than more of the same.
- Add episodes later with `RESUME=1 scripts/05_record.sh`, keeping the same task string, cameras and calibration.

## Before training

1. `scripts/06_review.sh <n>` for several episodes. Check both camera views are the right cameras and in focus.
2. Remove or re-record episodes where the grasp failed or you fumbled (`lerobot-edit-dataset --help`).
3. `scripts/07_replay.sh 0` with the workspace clear. If replay looks nothing like the demo, calibration is the problem and training won't fix it.

## After training

- Roll out with the scene set up like the demos. Count success over a fixed number of trials (for example 10) and write the number down; "it looked okay" does not tell you whether the next change helped.
- Changing the cameras, lights or calibration after recording makes a trained policy worse. Re-record rather than hoping.
