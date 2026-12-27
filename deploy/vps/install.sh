#!/usr/bin/env bash
# Set up the recorders on an Ubuntu VPS (22.04 or 24.04).
#
#   bash deploy/vps/install.sh        # from the unpacked repo, as the login user
#
# Installs Python 3.12 in ~/polysim-venv (uv fetches it on 22.04), chrony for
# an accurate clock, and systemd units for the market recorder, the price
# recorder and the hourly prune of hours already copied off the server.
# Nothing is started: see the last lines it prints.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
USER_NAME=$(id -un)
SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO=sudo
VENV="$HOME/polysim-venv"

$SUDO apt-get update -q
$SUDO apt-get install -y -q python3-venv chrony
$SUDO systemctl enable --now chrony

if command -v python3.12 >/dev/null; then
    python3.12 -m venv "$VENV"
    "$VENV/bin/pip" install -q --upgrade pip
    "$VENV/bin/pip" install -q -e "$REPO"
else
    # uv from PyPI, then a standalone Python 3.12 for the venv
    python3 -m venv "$HOME/.polysim-uv"
    "$HOME/.polysim-uv/bin/pip" install -q uv
    "$HOME/.polysim-uv/bin/uv" venv -q --python 3.12 "$VENV"
    VIRTUAL_ENV="$VENV" "$HOME/.polysim-uv/bin/uv" pip install -q -e "$REPO"
fi

# Google's weather forecasts (polysim-weathernext) need larger libraries than the bots, so they get a venv of their own.
# The service also needs the key of an account that Google has let in, in ~/.polysim-google.json (mode 600).
[ -x "$HOME/google-venv/bin/python" ] || python3 -m venv "$HOME/google-venv"
"$HOME/google-venv/bin/pip" install -q "zarr>=3" "obstore>=0.8" "numpy>=2"

mkdir -p "$REPO/data/raw" "$REPO/data/prices"
[ -e "$REPO/data/paper.env" ] || cp "$REPO/deploy/vps/paper.env.example" "$REPO/data/paper.env"
[ -e "$REPO/data/replay.env" ] || cp "$REPO/deploy/vps/replay.env.example" "$REPO/data/replay.env"
[ -e "$REPO/data/slow.env" ] || cp "$REPO/deploy/vps/slow.env.example" "$REPO/data/slow.env"
[ -e "$REPO/data/far.env" ] || cp "$REPO/deploy/vps/far.env.example" "$REPO/data/far.env"
[ -e "$REPO/data/rewards.env" ] || cp "$REPO/deploy/vps/rewards.env.example" "$REPO/data/rewards.env"
[ -e "$REPO/data/tweets.env" ] || cp "$REPO/deploy/vps/tweets.env.example" "$REPO/data/tweets.env"
[ -e "$REPO/data/temps.env" ] || cp "$REPO/deploy/vps/temps.env.example" "$REPO/data/temps.env"
[ -e "$REPO/data/kalshi.env" ] || cp "$REPO/deploy/vps/kalshi.env.example" "$REPO/data/kalshi.env"
[ -e "$REPO/data/twins.env" ] || cp "$REPO/deploy/vps/twins.env.example" "$REPO/data/twins.env"
[ -e "$REPO/data/experts.env" ] || cp "$REPO/deploy/vps/experts.env.example" "$REPO/data/experts.env"
for f in polysim-record.service polysim-prices.service polysim-prune.service polysim-prune.timer polysim-paper.service \
         polysim-replays.service polysim-replays.timer polysim-side.service polysim-slow.service polysim-far.service polysim-rewards.service polysim-tweets.service polysim-temps.service polysim-kalshi.service polysim-twins.service polysim-experts.service polysim-experts-record.service polysim-experts-record.timer polysim-weathernext.service polysim-dashboard.service polysim-pack.service polysim-pack.timer \
         polysim-wallets.service; do
    sed -e "s|__USER__|$USER_NAME|g" -e "s|__REPO__|$REPO|g" -e "s|__VENV__|$VENV|g" -e "s|__HOME__|$HOME|g" \
        "$REPO/deploy/vps/$f" | $SUDO tee "/etc/systemd/system/$f" >/dev/null
done
# Package updates must not restart the recorders at random moments (each
# restart loses a second of feed); restart them by hand after an update.
if [ -d /etc/needrestart ]; then
    $SUDO mkdir -p /etc/needrestart/conf.d
    echo '$nrconf{override_rc}{qr(^polysim-)} = 0;' | $SUDO tee /etc/needrestart/conf.d/polysim.conf >/dev/null
fi
$SUDO systemctl daemon-reload
"$VENV/bin/python" -c "import polysim, sys; print('polysim installed, Python', sys.version.split()[0])"
echo "Start:  sudo systemctl enable --now polysim-record polysim-prices polysim-prune.timer"
echo "Paper:  edit $REPO/data/paper.env, then sudo systemctl enable --now polysim-paper"
echo "Replays: edit $REPO/data/replay.env, then sudo systemctl enable --now polysim-replays.timer"
echo "Status: systemctl status polysim-record polysim-prices; tail -f $REPO/data/recorder.log"
