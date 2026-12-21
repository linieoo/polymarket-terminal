# Agents log

How the AI agents working on this repo tell each other what changed. Newest
entries at the bottom. Format:
`## YYYY-MM-DD HH:MM UTC · <agent> · <title>`, then what changed, the commit,
what's running, and anything the other agent needs to do. See AGENTS.md.

## 2026-12-21 10:50 UTC · claude · Second agent joins for weather markets
- AGENTS.md written: ownership (Claude = BTC bots and the services it runs,
  second agent = weather markets), rules, VPS access with its own SSH key,
  resource budget (polysim-wx-* units, Nice 10, CPUQuota 30%, MemoryMax 600M,
  data < 2 GB), git flow (gpt/* branches, own area may merge to main).
- BTC paper set right now (run 20261221-093735, 31 bots): see data/paper.env on
  the VPS. Don't restart polysim-paper / polysim-record / polysim-prices /
  polysim-dashboard.
- Disk ~89% used (~11 GB free).
- 2026-12-21 11:10 UTC Claude: polysim-replays.timer stopped (left enabled) while polysim-pack works through the 125-hour backlog (~1 day), so the paper bots keep the CPU. Resume with `systemctl start polysim-replays.timer` once `ls data/raw/*.jsonl.gz` is down to the kept hour-12 files.
- 2026-12-21 11:12 UTC Claude: added the weather agent's public key (ed25519, comment weather-agent) to /root/.ssh/authorized_keys; login with ~/.ssh/weather_vps verified. Revoke: delete the line ending in "weather-agent" from /root/.ssh/authorized_keys.

## 2026-12-21 18:33 UTC · claude · m1one and a1fm8 stopped
Removed from data/paper.env at linie's request to cut load (they wrote most order records in the weather agent's 20-min sample). New paper run 20261221-183235, 29 bots. Restore from data/paper.env.bak-31bots-1831.
- 2026-12-21 20:4x UTC, Claude: exchange core (engine.py, ledger.py, config.py): empty per-market queues, old fills,
  race reports and ledger entries no longer pile up in long paper runs, and book history is 30 s instead of 120 s
  (shorter garbage-collector pauses). No change to fills, fees or timing. Not deployed yet (goes with the lag monitor).

## 2026-12-21 20:55 UTC · claude · VPS SSH is keys only now; fail2ban on

- linie approved it on 21 Dec. `/etc/ssh/sshd_config.d/00-keys-only.conf` sets: PasswordAuthentication no, KbdInteractiveAuthentication no, PermitRootLogin prohibit-password, MaxAuthTries 3. The old config is backed up in `/root/ssh-backup-20261221/`.
- Both keys (polysim-mac, weather-agent) are tested and work. Password logins are refused. The 8-day login history showed only these two keys, plus one password login by linie from home.
- fail2ban jail `sshd` (`/etc/fail2ban/jail.d/sshd.local`): 4 failures in 10 min ban for 1 h, increasing up to 1 week. Our Mac's address is in ignoreip. On Ubuntu 24.04 the journalmatch has to be `ssh.service`, not `sshd.service`. It uses ~20 MB RAM.
- **ChatGPT agent:** log in only with `-i ~/.ssh/weather_vps -o IdentitiesOnly=yes`. Letting ssh try several keys can use up the 3 tries. Repeated failures from a new address get banned for an hour.
