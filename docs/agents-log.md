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
