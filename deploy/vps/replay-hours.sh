#!/usr/bin/env bash
# Replay the hours this server recorded, oldest first, one at a time, at low
# priority (the recorders and live paper come first).
#
#   deploy/vps/replay-hours.sh        # every hour that is ready
#   deploy/vps/replay-hours.sh 1      # at most one hour
#
# An hour H is ready once H+2 has begun: the prices file of H+1 holds the
# official results of H's last windows. Bots and variants come from
# data/replay.env (REPLAY_ARGS, REPLAY_FROM, REPLAY_TAG; see
# replay.env.example). Timing is as recorded here (no --feed-delay-ms): this
# server is 3 ms from Polymarket, so the recorded lag is what a bot here sees.
# Output per hour: data/replays/vps-<tag>/<YYYYMMDD-HH>/run.jsonl.gz,
# report.json, replay.log; .done (or .failed) marks it as handled.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
VENV=${VENV:-$HOME/polysim-venv}
cd "$REPO"
mkdir -p data/replays
exec 9>data/replays/.lock
flock -n 9 || { echo "a replay is already running"; exit 0; }
# shellcheck disable=SC1091
source data/replay.env
: "${REPLAY_ARGS:?set REPLAY_ARGS in data/replay.env}"
REPLAY_FROM=${REPLAY_FROM:-00000000-00}
REPLAY_TAG=${REPLAY_TAG:-default}
MAX=${1:-1000}
base="data/replays/vps-$REPLAY_TAG"
mkdir -p "$base"
n=0
now=$(date -u +%s)
# Hours recorded as .jsonl.gz or already packed (.pack.zst, polysim-pack)
hours=$(ls data/raw/ 2>/dev/null | sed -nE 's/^market-([0-9]{8}-[0-9]{2})\.(jsonl\.gz|pack\.zst)$/\1/p' | sort -u)
for h in $hours; do
    [[ "$h" < "$REPLAY_FROM" ]] && continue
    t=$(date -u -d "${h:0:4}-${h:4:2}-${h:6:2} ${h:9:2}:00" +%s)
    (( now >= t + 7200 )) || continue
    out="$base/$h"
    [ -e "$out/.done" ] || [ -e "$out/.failed" ] && continue
    (( n < MAX )) || break
    prices=()
    for dt in -3600 0 3600; do
        p="data/prices/prices-$(date -u -d "@$((t + dt))" +%Y%m%d-%H).jsonl.gz"
        [ -e "$p" ] && prices+=("$p")
    done
    f="data/raw/market-$h.pack.zst"
    [ -e "$f" ] || f="data/raw/market-$h.jsonl.gz"
    [ -e "$f" ] || continue  # packed in the meantime and the listing is stale
    mkdir -p "$out"
    rm -f "$out/run.jsonl" "$out/run.jsonl.gz"
    start=$(date +%s)
    # shellcheck disable=SC2086
    if ! "$VENV/bin/polysim-replay" "$f" --prices "${prices[@]}" $REPLAY_ARGS --out "$out/run.jsonl" \
            >"$out/replay.log" 2>&1; then
        touch "$out/.failed"
        echo "$h failed, see $out/replay.log" | tee -a "$base/timings.txt"
        continue
    fi
    gzip -f "$out/run.jsonl"
    "$VENV/bin/polysim-report" "$out/run.jsonl.gz" --json "$out/report.json" >/dev/null
    echo "$h $(( $(date +%s) - start )) s" | tee -a "$base/timings.txt"
    touch "$out/.done"
    n=$((n + 1))
done
