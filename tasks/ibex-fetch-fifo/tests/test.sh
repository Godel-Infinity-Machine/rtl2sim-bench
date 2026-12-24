#!/bin/sh
# Harbor restores the single model artifact into a fresh copy of the environment.
set -eu
dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
app=${APP_DIR:-/app}
logs=${VERIFIER_LOGS:-/logs/verifier}
# The host user reads Docker bind-mounted reports. Keep the scoring inputs
# private, then publish only the aggregate report and scalar reward.
umask 077
mkdir -p "$logs"
printf '0\n' > "$logs/reward.txt"
if [ "$(id -u)" = 0 ]; then
    chmod 700 "$dir" "$logs"
    chmod 600 "$dir/heldout.jsonl"
fi
python3 -I -B "$app/probe.py" "$app/model.py" --data "$dir/heldout.jsonl" --output "$logs/report.json"
python3 -I -c 'import json,sys; print(int(json.load(open(sys.argv[1]))["reward"] == 1))' "$logs/report.json" > "$logs/reward.txt"
chmod 644 "$logs/report.json" "$logs/reward.txt"
if [ "$(id -u)" = 0 ]; then chmod 755 "$logs"; fi
