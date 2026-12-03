#!/bin/bash
# Look through the recorded episodes in the Rerun viewer. Usage: scripts/06_review.sh [episode-index, default 0]
# Delete or re-record bad episodes before training (see docs/data-collection.md).
source "$(dirname "$0")/_common.sh"
run lerobot-dataset-viz --repo-id "$DATASET_ID" --episode-index "${1:-0}"
