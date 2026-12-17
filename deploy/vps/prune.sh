#!/usr/bin/env bash
# Delete hourly recordings that polysim-pull has copied off this server.
#
# A file is only ever deleted when its "<file>.copied" marker exists (written
# by polysim-pull after the checksum matched on the other computer). Copied
# files older than KEEP_HOURS go; when free disk falls below MIN_FREE_GB,
# copied files go oldest first whatever their age. Files not copied are never
# touched: the recorder stops itself if the disk fills up.
set -euo pipefail
DATA=${DATA:-$HOME/polymarket-terminal/data}
KEEP_HOURS=${KEEP_HOURS:-24}
MIN_FREE_GB=${MIN_FREE_GB:-15}

free_gb() { df -P -BG "$DATA" | awk 'NR==2 {gsub("G", "", $4); print $4}'; }

copied_oldest_first() {
    find "$DATA/raw" "$DATA/prices" -maxdepth 1 \( -name '*.jsonl.gz.copied' -o -name '*.pack.zst.copied' \) \
        -printf '%T@ %p\n' 2>/dev/null \
        | sort -n | cut -d' ' -f2-
}

n=0
while IFS= read -r marker; do
    [ -n "$marker" ] || continue
    f=${marker%.copied}
    [ -e "$f" ] || { rm -f -- "$marker"; continue; }
    if [ -n "$(find "$f" -mmin +$((KEEP_HOURS * 60)))" ] || [ "$(free_gb)" -lt "$MIN_FREE_GB" ]; then
        rm -f -- "$f" "$marker"
        n=$((n + 1))
    fi
done < <(copied_oldest_first)
echo "$(date -u +%FT%TZ) pruned $n copied files, $(free_gb) GB free"
