"""Live P&L dashboard of a paper run, in the browser.

    polysim-dashboard --paper-dir data/paper --port 8787

Follows the newest run in ``--paper-dir`` (or ``--run``), reads its
telemetry as it grows and serves a page with each bot's settled P&L over
time (cumulative, one point per settled window) and a table: P&L, windows,
win rate, worst window, max drawdown, fills, fees, open cost. The page
refreshes every 5 s. Listens on 127.0.0.1 only: open it through an SSH
tunnel (``ssh -L 8787:127.0.0.1:8787 server``).
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .fastjson import loads


class Tracker:
    """Settled P&L per bot from telemetry rows (fills and settlements)."""

    def __init__(self) -> None:
        self.cost: dict[tuple[str, str], float] = defaultdict(float)  # (bot, asset) -> money in (fees included)
        self.fees: dict[str, float] = defaultdict(float)
        self.fills: dict[str, int] = defaultdict(int)
        self.pending: dict[tuple[str, str], float] = {}  # (bot, market) -> P&L of its settled assets so far
        self.seen_asset: set[tuple[str, str]] = set()
        self.windows: dict[str, list[tuple[int, float]]] = defaultdict(list)  # bot -> [(settle ts, P&L)]
        self._last_market: dict[tuple[str, str], int] = {}
        self.known: set[str] = set()  # every bot of the run, also before its first fill

    def row(self, r: dict) -> None:
        t = r.get("type")
        if t == "bot_run":
            self.known.add(r["bot_id"])
        elif t == "fill":
            bot, asset = r["bot_id"], r["asset"]
            notional = r["price_u"] * r["size_u"] / 1e12
            fee = float(r.get("fee") or 0)
            self.cost[(bot, asset)] += (notional if r["side"] == "BUY" else -notional) + fee
            self.fees[bot] += fee
            self.fills[bot] += 1
        elif t == "settlement":
            bot, asset, market = r["bot_id"], r["asset"], r.get("market", "")
            if (bot, asset) in self.seen_asset:
                return
            self.seen_asset.add((bot, asset))
            pnl = float(r.get("payout") or 0) - self.cost.pop((bot, asset), 0.0)
            key = (bot, market)
            self.pending[key] = self.pending.get(key, 0.0) + pnl
            # a market settles both assets at the same ts: book the window once both are in
            if self._last_market.get(key) == r.get("ts"):
                self._close(bot, key, r["ts"])
            else:
                self._last_market[key] = r.get("ts")

    def _close(self, bot: str, key, ts: int) -> None:
        self.windows[bot].append((ts, self.pending.pop(key, 0.0)))

    def flush_single(self) -> None:
        """Windows where the bot held only one asset (one settlement row)."""
        for key in list(self.pending):
            bot = key[0]
            self._close(bot, key, self._last_market.get(key) or 0)

    def snapshot(self) -> dict:
        self.flush_single()
        bots = sorted(set(self.windows) | set(self.fills) | self.known)
        table, series = [], {}
        for b in bots:
            done = sorted(self.windows.get(b, []))  # by settlement time: rows can come out of order
            ws = [x for _, x in done]
            peak = dd = cum = 0.0
            pts = []
            for ts, x in done:
                cum += x
                peak = max(peak, cum)
                dd = max(dd, peak - cum)
                pts.append((ts, round(cum, 2)))
            series[b] = pts
            open_cost = sum(v for (bb, _), v in self.cost.items() if bb == b and v > 0)
            table.append({"bot": b, "pnl": round(cum, 2), "windows": len(ws),
                          "win_rate": round(sum(1 for x in ws if x > 0) / len(ws), 3) if ws else None,
                          "worst": round(min(ws), 2) if ws else None, "max_drawdown": round(dd, 2),
                          "fills": self.fills.get(b, 0), "fees": round(self.fees.get(b, 0.0), 2),
                          "open_cost": round(open_cost, 2)})
        return {"bots": table, "series": series}


class Follower(threading.Thread):
    """Reads the newest run's telemetry.jsonl as it grows."""

    def __init__(self, paper_dir: Path, run: str | None) -> None:
        super().__init__(daemon=True)
        self.paper_dir, self.run_name = paper_dir, run
        self.lock = threading.Lock()
        self.tracker = Tracker()
        self.path: Path | None = None
        self.pos = 0
        self.updated = 0.0

    def _newest(self) -> Path | None:
        if self.run_name:
            return self.paper_dir / self.run_name / "telemetry.jsonl"
        runs = sorted(p for p in self.paper_dir.iterdir() if (p / "telemetry.jsonl").exists())
        return runs[-1] / "telemetry.jsonl" if runs else None

    def run(self) -> None:
        while True:
            try:
                path = self._newest()
                if path != self.path:  # a new run: start over
                    with self.lock:
                        self.path, self.pos, self.tracker = path, 0, Tracker()
                if path is not None and path.exists():
                    with open(path, "rb") as fh:
                        fh.seek(self.pos)
                        chunk = fh.read()
                    end = chunk.rfind(b"\n") + 1  # whole lines only
                    with self.lock:
                        for line in chunk[:end].splitlines():
                            if b'"fill"' not in line and b'"settlement"' not in line and b'"bot_run"' not in line:
                                continue
                            try:
                                self.tracker.row(loads(line))
                            except (ValueError, KeyError, TypeError):
                                continue
                        self.pos += end
                        self.updated = time.time()
            except OSError:
                pass
            time.sleep(5)

    def data(self) -> dict:
        with self.lock:
            snap = self.tracker.snapshot()
            snap["run"] = str(self.path.parent.name) if self.path else None
            snap["updated"] = self.updated
            return snap


PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Paper P&amp;L</title>
<style>
body{font:14px system-ui,sans-serif;margin:20px;background:#0f1115;color:#ddd}
h1{font-size:18px;margin:0 0 4px} .sub{color:#888;margin-bottom:12px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}
.card{background:#171a21;border:1px solid #2a2f3a;border-radius:6px;padding:8px}.card h2{font-size:14px;margin:0 0 4px;font-weight:600}
.card h2 span{font-weight:400;color:#999;margin-left:8px}.card canvas{width:100%;height:220px;display:block}
table{border-collapse:collapse;margin-top:14px;background:#171a21}
td,th{padding:5px 10px;border-bottom:1px solid #2a2f3a;text-align:right} th{color:#999;font-weight:600}
td:first-child,th:first-child{text-align:left} .sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
.pos{color:#3fb950}.neg{color:#f85149} label{cursor:pointer}
</style></head><body>
<h1>Paper trading: settled P&amp;L per bot</h1><div class="sub" id="sub"></div>
<div id="grid"></div><table id="t"></table>
<script>
const COLORS=["#2563eb","#dc2626","#16a34a","#9333ea","#ea580c","#0891b2","#ca8a04","#db2777","#4b5563","#65a30d","#7c3aed","#0d9488","#b91c1c","#1d4ed8"];
let hidden=new Set(), last=null;
function fmt(x){return x==null?"":(x>0?"+":"")+x.toFixed(2)}
function hhmm(t){return new Date(t).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}
function panel(c,s,t0,t1){
  const r=window.devicePixelRatio||1,W=c.clientWidth,H=c.clientHeight;
  c.width=W*r;c.height=H*r;const g=c.getContext("2d");g.scale(r,r);g.clearRect(0,0,W,H);
  const L=62,R=10,T=8,B=34;let y0=0,y1=0;s.forEach(([t,v])=>{y0=Math.min(y0,v);y1=Math.max(y1,v)});
  if(y1==y0)y1=y0+1;const pad=(y1-y0)*0.1;y0-=pad;y1+=pad;
  const X=t=>L+(t-t0)/(t1-t0)*(W-L-R),Y=v=>T+(y1-v)/(y1-y0)*(H-T-B);
  g.font="11px system-ui";g.lineWidth=1;
  const raw=(y1-y0)/4,m=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,5,10].map(k=>k*m).find(k=>k>=raw);
  for(let v=Math.ceil(y0/st)*st;v<=y1;v+=st){const y=Y(v);g.strokeStyle="#262b35";g.beginPath();g.moveTo(L,y);g.lineTo(W-R,y);g.stroke();
    g.fillStyle="#9aa0aa";const lab="$"+(st<1?v.toFixed(st<0.1?2:1):Math.round(v));g.fillText(lab,L-4-g.measureText(lab).width,y+4)}
  const nx=Math.max(2,Math.floor((W-L-R)/80));for(let i=0;i<=nx;i++){const t=t0+(t1-t0)*i/nx,x=X(t);g.strokeStyle="#262b35";g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();
    g.fillStyle="#9aa0aa";const lab=hhmm(t),w=g.measureText(lab).width;g.fillText(lab,Math.max(L,Math.min(x-w/2,W-R-w)),H-B+14)}
  g.fillStyle="#777";g.fillText("time",(W-L)/2+L-10,H-4);
  g.save();g.translate(10,T+(H-T-B)/2);g.rotate(-Math.PI/2);g.fillText("profit",-14,0);g.restore();
  g.strokeStyle="#555";g.beginPath();g.moveTo(L,Y(0));g.lineTo(W-R,Y(0));g.stroke();
  if(!s.length){g.fillStyle="#777";g.fillText("no settled windows yet",L+10,Y(0)-6);return}
  const pts=[[t0,0],...s],z=Y(0);
  for(const [col,fill,top,h] of [["#3fb950","rgba(63,185,80,.15)",T,z-T],["#f85149","rgba(248,81,73,.15)",z,H-B-z]]){
    g.save();g.beginPath();g.rect(L,top,W-L-R,h);g.clip();
    g.beginPath();g.moveTo(X(pts[0][0]),z);pts.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.lineTo(X(pts[pts.length-1][0]),z);g.closePath();g.fillStyle=fill;g.fill();
    g.beginPath();pts.forEach(([t,v],i)=>i?g.lineTo(X(t),Y(v)):g.moveTo(X(t),Y(v)));g.strokeStyle=col;g.lineWidth=2;g.stroke();
    s.forEach(([t,v])=>{g.beginPath();g.arc(X(t),Y(v),2.5,0,7);g.fillStyle=col;g.fill()});g.restore()}
}
function draw(d){
  let t0=Infinity,t1=-Infinity;Object.values(d.series).forEach(s=>s.forEach(([t])=>{t0=Math.min(t0,t);t1=Math.max(t1,t)}));
  if(!isFinite(t0)){t0=Date.now()-3600e3;t1=Date.now()} if(t1==t0)t1=t0+60000;
  const grid=document.getElementById("grid");
  grid.innerHTML=d.bots.filter(b=>!hidden.has(b.bot)).map(b=>`<div class="card"><h2>${b.bot}<span class="${b.pnl>=0?"pos":"neg"}">${fmt(b.pnl)}</span>`+
    `<span>${b.fills} trades · ${b.windows} windows${b.win_rate==null?"":" · "+(b.win_rate*100).toFixed(0)+"% won"}</span></h2><canvas data-b="${b.bot}"></canvas></div>`).join("");
  grid.querySelectorAll("canvas").forEach(c=>panel(c,d.series[c.dataset.b]||[],t0,t1));
}
function table(d){
  let h="<tr><th>bot</th><th>P&amp;L</th><th>windows</th><th>win rate</th><th>worst window</th><th>max drawdown</th><th>trades (fills)</th><th>fees</th><th>open cost</th></tr>";
  d.bots.forEach((b,i)=>{h+=`<tr><td><label><input type="checkbox" data-b="${b.bot}" ${hidden.has(b.bot)?"":"checked"}> <span class="sw" style="background:${COLORS[i%COLORS.length]}"></span>${b.bot}</label></td>`+
   `<td class="${b.pnl>=0?"pos":"neg"}">${fmt(b.pnl)}</td><td>${b.windows}</td><td>${b.win_rate==null?"":(b.win_rate*100).toFixed(0)+"%"}</td>`+
   `<td>${fmt(b.worst)}</td><td>${b.max_drawdown.toFixed(2)}</td><td>${b.fills}</td><td>${b.fees.toFixed(2)}</td><td>${b.open_cost.toFixed(2)}</td></tr>`});
  const t=document.getElementById("t");t.innerHTML=h;
  t.querySelectorAll("input").forEach(e=>e.onchange=()=>{e.checked?hidden.delete(e.dataset.b):hidden.add(e.dataset.b);draw(last)});
}
async function tick(){try{const d=await (await fetch("data")).json();last=d;
  document.getElementById("sub").textContent=`run ${d.run} · updated ${new Date(d.updated*1000).toLocaleTimeString()} · refreshes every 5 s`;
  draw(d);table(d)}catch(e){document.getElementById("sub").textContent="no data: "+e}}
tick();setInterval(tick,5000);window.onresize=()=>last&&draw(last);
</script></body></html>"""


def make_handler(follower: Follower):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/data"):
                body, ctype = json.dumps(follower.data()).encode(), "application/json"
            else:
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Live P&L dashboard of a paper run")
    ap.add_argument("--paper-dir", default="data/paper")
    ap.add_argument("--run", default=None, help="run folder name (default: the newest)")
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args(argv)
    f = Follower(Path(args.paper_dir), args.run)
    f.start()
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(f)).serve_forever()


if __name__ == "__main__":
    main()
