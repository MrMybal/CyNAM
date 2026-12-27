#!/bin/sh
# Several trainings one after the other: sh trial/lane.sh "clarinet A --hidden 64,64" "piano B ..."
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=3
for job in "$@"; do
    .venv/Scripts/python -B trial/train.py $job || echo "FAILED: $job"
done
