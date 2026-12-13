#!/bin/bash
# One bounded local run. Relaunch with the same two arguments to resume.
set -eu
cd "$(dirname "$0")/.."
run="${1:?run name required}"
until_iso="${2:?ISO timestamp with timezone required}"
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
out="$PWD/track-a-cad/out/$run"
mkdir -p "$out"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
end=$(.venv/bin/python -c 'from datetime import datetime; import sys; print(int(datetime.fromisoformat(sys.argv[1]).timestamp()))' "$until_iso")
attempt=0
while (( $(date +%s) < end-300 && attempt < 4 )); do
    attempt=$((attempt+1))
    echo "$(date) starting attempt $attempt" >> "$out/train.log"
    if /usr/bin/caffeinate -i -t "$((end-$(date +%s)))" /usr/bin/nice -n 10 "$PWD/.venv/bin/python" -u track-b-sim/night_train.py --folder "$out" --until "$until_iso" >> "$out/train.log" 2>&1; then
        exit 0
    fi
    sleep 10
done
exit 1
