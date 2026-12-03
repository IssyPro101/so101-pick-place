#!/bin/bash
# Code as policy. Thin wrapper: scripts/10_cap.sh <command> ...  is  python -m cap <command> ...
# Commands: calibrate | colours | prompt | gen | run | ask   (python -m cap --help)
cd "$(dirname "$0")/.." && exec python -m cap "$@"
