#!/bin/bash
# Train a policy on the recorded dataset. Usage: scripts/08_train.sh act|smolvla [extra lerobot-train flags]
#   ACT      52M params, trains from scratch, the simplest thing that works. ~31 min / 10k steps on a 16GB RTX 5060 Ti at batch 8 (measured).
#   SmolVLA  450M, fine-tunes a pretrained base, takes the TASK sentence. ~3 h / 20k steps on the same card at batch 16 (measured).
# Env overrides: STEPS, BATCH, RUN_NAME. Output: outputs/train/<RUN_NAME>/checkpoints/last/pretrained_model
source "$(dirname "$0")/_common.sh"
cd "$ROOT"
POLICY="${1:?usage: $0 act|smolvla [extra flags]}"; shift
RUN_NAME="${RUN_NAME:-${POLICY}_$(basename "$DATASET_ID")}"
COMMON=(--dataset.repo_id="$DATASET_ID" --policy.device="$DEVICE" --policy.push_to_hub=false
        --output_dir="outputs/train/$RUN_NAME" --job_name="$RUN_NAME" --wandb.enable=false)
case "$POLICY" in
  act)     CMD=(lerobot-train "${COMMON[@]}" --policy.type=act --batch_size="${BATCH:-8}" --steps="${STEPS:-10000}" --save_freq="${STEPS:-10000}") ;;
  smolvla) # the base model has 3 camera slots; --policy.empty_cameras pads the ones you don't have
           NCAM=0; for v in CAMERA1 CAMERA2 CAMERA3; do [ -n "${!v:-}" ] && NCAM=$((NCAM+1)); done
           CMD=(lerobot-train "${COMMON[@]}" --policy.path=lerobot/smolvla_base --policy.empty_cameras=$((3-NCAM))
                --batch_size="${BATCH:-16}" --steps="${STEPS:-20000}" --save_freq="${STEPS:-20000}") ;;
  *) echo "policy must be act or smolvla" >&2; exit 2 ;;
esac
df -h "$ROOT" | tail -1 | awk '{print "disk free here: " $4}'
run "${CMD[@]}" "$@"
echo "Checkpoint: outputs/train/$RUN_NAME/checkpoints/last/pretrained_model"
