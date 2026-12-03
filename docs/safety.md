# Safety

- **Clamp both arms to the table.** An unclamped arm walks and tips.
- **Right supply, right arm.** The follower runs on 12 V, the leader on 5 V. A 12 V supply on the leader burns its servos.
- **Keep a hand near Ctrl+C** on every rollout, especially the first ones. Use `MAX_STEP=10` to limit how far the follower may jump in one step.
- **Clear the workspace** before `07_replay.sh` and `09_rollout.sh`. The arm does not know a person or a cup is there.
- **Keep fingers out of the joints and gripper.** The servos are strong enough to pinch.
- **Don't leave it holding.** Releasing torque (quit the script) when you walk away stops servo overheating, and lets the arm fall: support the arm first.
- Unplug the follower's power before rewiring or reseating any cable.
