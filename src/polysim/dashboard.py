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
import calendar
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
        self.open_fills: dict[tuple[str, str], list] = defaultdict(list)  # (bot, asset) -> [ts, side, price, shares, fee]
        self.trades: dict[str, list] = defaultdict(list)  # bot -> [ts, pnl, side, price, shares, won]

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
            self.open_fills[(bot, asset)].append([r["ts"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, fee])
        elif t == "settlement":
            bot, asset, market = r["bot_id"], r["asset"], r.get("market", "")
            if (bot, asset) in self.seen_asset:
                return
            self.seen_asset.add((bot, asset))
            fills = self.open_fills.pop((bot, asset), [])
            held = sum(sh if sd == "BUY" else -sh for _, sd, _, sh, _ in fills)
            per_share = float(r.get("payout") or 0) / held if held > 1e-9 else 0.0
            for ts, sd, px, sh, fee in fills:  # each trade's own settled P&L
                sign = 1.0 if sd == "BUY" else -1.0
                self.trades[bot].append([ts, sign * sh * (per_share - px) - fee, sd, px, sh, bool(r.get("winner"))])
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
        trades = {}
        for b in bots:
            pend = [[f[0], None, f[1], f[2], f[3], None] for (bb, _), fs in self.open_fills.items() if bb == b for f in fs]
            cum, pts = 0.0, []
            for ts, pnl, sd, px, sh, won in sorted(self.trades.get(b, []) + pend, key=lambda x: x[0]):
                if pnl is not None:
                    cum += pnl
                pts.append([ts, round(cum, 2), None if pnl is None else round(pnl, 2), sd, px, round(sh, 2), won])
            trades[b] = pts
        return {"bots": table, "series": series, "trades": trades}


def merged(trackers: list[Tracker]) -> Tracker:
    """One view of several runs in run order: each bot id continues its line
    through restarts. Unsettled fills and open cost count from the newest run
    only (a restart drops the old run's open positions)."""
    m = Tracker()
    for t in trackers:
        t.flush_single()
        for b, ws in t.windows.items():
            m.windows[b].extend(ws)
        for b, tr in t.trades.items():
            m.trades[b].extend(tr)
        for b, n in t.fills.items():
            m.fills[b] += n
        for b, x in t.fees.items():
            m.fees[b] += x
        m.known |= t.known
    if trackers:
        m.open_fills, m.cost = trackers[-1].open_fills, trackers[-1].cost
    return m


def run_start_ms(name: str) -> int | None:
    try:
        return int(calendar.timegm(time.strptime(name[:15], "%Y%m%d-%H%M%S")) * 1000)
    except ValueError:
        return None


class Follower(threading.Thread):
    """Reads every run since ``since`` (finished runs once, the newest as it grows)."""

    CHUNK = 64 << 20

    def __init__(self, paper_dir: Path, run: str | None, since: str = "") -> None:
        super().__init__(daemon=True)
        self.paper_dir, self.run_name, self.since = paper_dir, run, since
        self.lock = threading.Lock()
        self.trackers: dict[str, Tracker] = {}  # run name -> tracker, in run order
        self.pos: dict[str, int] = {}
        self.updated = 0.0
        self.loading = True  # until every run has been read to its end once

    def _runs(self) -> list[str]:
        if self.run_name:
            return [self.run_name]
        return sorted(p.name for p in self.paper_dir.iterdir()
                      if p.name >= self.since and (p / "telemetry.jsonl").exists())

    def _read(self, run: str) -> None:
        path = self.paper_dir / run / "telemetry.jsonl"
        with open(path, "rb") as fh:
            fh.seek(self.pos.get(run, 0))
            while True:
                chunk = fh.read(self.CHUNK)
                end = chunk.rfind(b"\n") + 1  # whole lines only
                if end == 0:
                    break
                with self.lock:
                    t = self.trackers.setdefault(run, Tracker())
                    for line in chunk[:end].splitlines():
                        if b'"fill"' not in line and b'"settlement"' not in line and b'"bot_run"' not in line:
                            continue
                        try:
                            t.row(loads(line))
                        except (ValueError, KeyError, TypeError):
                            continue
                    self.pos[run] = self.pos.get(run, 0) + end
                fh.seek(self.pos[run])
                if len(chunk) < self.CHUNK:
                    break

    def run(self) -> None:
        done: set[str] = set()
        while True:
            try:
                runs = self._runs()
                for i, run in enumerate(runs):
                    if run in done:
                        continue
                    self._read(run)
                    if i < len(runs) - 1:  # a newer run exists: this one is finished
                        done.add(run)
                with self.lock:
                    self.trackers = {r: self.trackers.setdefault(r, Tracker()) for r in runs}
                    self.loading = False
                    self.updated = time.time()
            except OSError:
                pass
            time.sleep(5)

    def data(self) -> dict:
        with self.lock:
            runs = list(self.trackers)
            ts = list(self.trackers.values())
            snap = merged(ts).snapshot()
            newest = ts[-1].known if ts else set()
            snap["running"] = sorted(newest)
            snap["runs"] = [[r, run_start_ms(r)] for r in runs]
            snap["run"] = runs[-1] if runs else None
            snap["updated"] = self.updated
            snap["loading"] = self.loading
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
#tip{position:fixed;pointer-events:none;background:#0b0d11;border:1px solid #3a4150;border-radius:5px;padding:6px 8px;font-size:12px;line-height:1.45;display:none;white-space:nowrap;z-index:9}
.stop{font-size:11px;color:#d29922;border:1px solid #d2992255;border-radius:3px;padding:0 4px;margin-left:6px}.mode{margin-bottom:10px}.mode button{background:#171a21;color:#ccc;border:1px solid #2a2f3a;padding:4px 10px;border-radius:4px;cursor:pointer}.mode button.on{background:#2a3140;color:#fff}
</style></head><body>
<h1>Paper trading: settled P&amp;L per bot (all runs today)</h1><div class="sub" id="sub"></div>
<div class="mode"><button data-m="trade" class="on">per trade</button> <button data-m="window">per window</button> &nbsp; <label><input type="checkbox" id="showstop" checked> show stopped bots</label> &nbsp; <label><input type="checkbox" id="sameaxis"> same time axis for all bots</label></div><div id="grid"></div><table id="t"></table><div id="tip"></div>
<script>
const COLORS=["#2563eb","#dc2626","#16a34a","#9333ea","#ea580c","#0891b2","#ca8a04","#db2777","#4b5563","#65a30d","#7c3aed","#0d9488","#b91c1c","#1d4ed8"];
let hidden=new Set(), last=null, mode="trade", RUNS=[];
function fmt(x){return x==null?"":(x>0?"+":"")+x.toFixed(2)}
function hhmm(t,span){const d=new Date(t),hm=d.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
  return span>20*3600e3?d.toLocaleDateString([], {month:"short",day:"numeric"})+" "+hm:hm}
function range(s,t0,t1){if(document.getElementById("sameaxis").checked||!s.length)return [t0,t1];
  let a=s[0][0],b=s[s.length-1][0];if(b-a<600e3){const m=(a+b)/2;a=m-300e3;b=m+300e3}const p=(b-a)*0.03;return [a-p,b+p]}
function panel(c,s,t0,t1,hi){
  const r=window.devicePixelRatio||1,W=c.clientWidth,H=c.clientHeight;
  c.width=W*r;c.height=H*r;const g=c.getContext("2d");g.scale(r,r);g.clearRect(0,0,W,H);
  const L=62,R=10,T=8,B=34;let y0=0,y1=0;s.forEach(([t,v])=>{y0=Math.min(y0,v);y1=Math.max(y1,v)});
  if(y1==y0)y1=y0+1;const pad=(y1-y0)*0.1;y0-=pad;y1+=pad;
  const X=t=>L+(t-t0)/(t1-t0)*(W-L-R),Y=v=>T+(y1-v)/(y1-y0)*(H-T-B);
  g.font="11px system-ui";g.lineWidth=1;
  const raw=(y1-y0)/4,m=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,5,10].map(k=>k*m).find(k=>k>=raw);
  for(let v=Math.ceil(y0/st)*st;v<=y1;v+=st){const y=Y(v);g.strokeStyle="#262b35";g.beginPath();g.moveTo(L,y);g.lineTo(W-R,y);g.stroke();
    g.fillStyle="#9aa0aa";const lab="$"+(st<1?v.toFixed(st<0.1?2:1):Math.round(v));g.fillText(lab,L-4-g.measureText(lab).width,y+4)}
  const nx=Math.max(2,Math.floor((W-L-R)/(t1-t0>20*3600e3?150:80)));for(let i=0;i<=nx;i++){const t=t0+(t1-t0)*i/nx,x=X(t);g.strokeStyle="#262b35";g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();
    g.fillStyle="#9aa0aa";const lab=hhmm(t,t1-t0),w=g.measureText(lab).width;g.fillText(lab,Math.max(L,Math.min(x-w/2,W-R-w)),H-B+14)}
  g.fillStyle="#777";g.fillText("time",(W-L)/2+L-10,H-4);
  g.save();g.translate(10,T+(H-T-B)/2);g.rotate(-Math.PI/2);g.fillText("profit",-14,0);g.restore();
  RUNS.slice(1).forEach(([n,t])=>{if(t==null||t<t0||t>t1)return;const x=X(t);g.strokeStyle="#4a5263";g.setLineDash([2,4]);g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();g.setLineDash([])});
  g.strokeStyle="#555";g.beginPath();g.moveTo(L,Y(0));g.lineTo(W-R,Y(0));g.stroke();
  c._X=X;c._Y=Y;if(!s.length){g.fillStyle="#777";g.fillText(mode=="trade"?"no trades yet":"no settled windows yet",L+10,Y(0)-6);return}
  const pts=[[s[0][0],0],...s],z=Y(0);
  for(const [col,fill,top,h] of [["#3fb950","rgba(63,185,80,.15)",T,z-T],["#f85149","rgba(248,81,73,.15)",z,H-B-z]]){
    g.save();g.beginPath();g.rect(L,top,W-L-R,h);g.clip();
    g.beginPath();g.moveTo(X(pts[0][0]),z);pts.forEach(([t,v])=>g.lineTo(X(t),Y(v)));g.lineTo(X(pts[pts.length-1][0]),z);g.closePath();g.fillStyle=fill;g.fill();
    g.beginPath();pts.forEach(([t,v],i)=>i?g.lineTo(X(t),Y(v)):g.moveTo(X(t),Y(v)));g.strokeStyle=col;g.lineWidth=2;g.stroke();
    s.forEach(p=>{g.beginPath();g.arc(X(p[0]),Y(p[1]),2.5,0,7);if(mode=="trade"&&p[2]==null){g.strokeStyle=col;g.lineWidth=1;g.stroke()}else{g.fillStyle=col;g.fill()}});g.restore()}
  if(hi!=null){const p=s[hi],x=X(p[0]);g.strokeStyle="#8b93a3";g.setLineDash([3,3]);g.lineWidth=1;g.beginPath();g.moveTo(x,T);g.lineTo(x,H-B);g.stroke();g.setLineDash([]);
    g.beginPath();g.arc(x,Y(p[1]),4.5,0,7);g.strokeStyle="#fff";g.stroke()}
}
function tipHtml(b,p){const t=new Date(p[0]).toLocaleTimeString();
  if(mode=="window")return `<b>${b}</b> · ${t}<br>window P&L <span class="${p[2]>=0?"pos":"neg"}">${fmt(p[2])}</span><br>total <span class="${p[1]>=0?"pos":"neg"}">${fmt(p[1])}</span>`;
  return `<b>${b}</b> · ${t}<br>${p[3]} ${p[5]} shares @ ${(p[4]*100).toFixed(0)}c`+
   (p[2]==null?`<br><span style="color:#999">not settled yet</span>`:`<br>trade P&L <span class="${p[2]>=0?"pos":"neg"}">${fmt(p[2])}</span> (${p[6]?"won":"lost"})`)+
   `<br>total <span class="${p[1]>=0?"pos":"neg"}">${fmt(p[1])}</span>`}
function hover(c,s,t0,t1){const tip=document.getElementById("tip");
  c.onmousemove=e=>{if(!s.length)return;const rc=c.getBoundingClientRect(),x=e.clientX-rc.left;let bi=0,bd=1e9;
    s.forEach((p,i)=>{const d=Math.abs(c._X(p[0])-x);if(d<bd){bd=d;bi=i}});panel(c,s,t0,t1,bi);
    tip.innerHTML=tipHtml(c.dataset.b,s[bi]);tip.style.display="block";
    tip.style.left=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8)+"px";tip.style.top=(e.clientY+14)+"px"};
  c.onmouseleave=()=>{tip.style.display="none";panel(c,s,t0,t1)}}
function pts(d,b){if(mode=="trade")return d.trades[b]||[];let prev=0;return (d.series[b]||[]).map(([t,v])=>{const r=[t,v,+(v-prev).toFixed(2)];prev=v;return r})}
function draw(d){
  let t0=Infinity,t1=-Infinity;d.bots.forEach(b=>pts(d,b.bot).forEach(([t])=>{t0=Math.min(t0,t);t1=Math.max(t1,t)}));
  if(!isFinite(t0)){t0=Date.now()-3600e3;t1=Date.now()} if(t1==t0)t1=t0+60000;
  RUNS=d.runs||[];const run=new Set(d.running||[]),show=document.getElementById("showstop").checked;
  const order=[...d.bots].sort((a,b)=>(run.has(b.bot)-run.has(a.bot))||a.bot.localeCompare(b.bot));
  const grid=document.getElementById("grid");
  grid.innerHTML=order.filter(b=>!hidden.has(b.bot)&&(show||run.has(b.bot))).map(b=>`<div class="card"><h2>${b.bot}${run.has(b.bot)?"":'<span class="stop">stopped</span>'}<span class="${b.pnl>=0?"pos":"neg"}">${fmt(b.pnl)}</span>`+
    `<span>${b.fills} trades · ${b.windows} windows${b.win_rate==null?"":" · "+(b.win_rate*100).toFixed(0)+"% won"}</span></h2><canvas data-b="${b.bot}"></canvas></div>`).join("");
  grid.querySelectorAll("canvas").forEach(c=>{const s=pts(d,c.dataset.b),[a,b]=range(s,t0,t1);panel(c,s,a,b);hover(c,s,a,b)});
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
  document.getElementById("sub").textContent=`${d.loading?"loading older runs… ":""}${(d.runs||[]).length} runs, newest ${d.run} · updated ${new Date(d.updated*1000).toLocaleTimeString()} · refreshes every 5 s`;
  draw(d);table(d)}catch(e){document.getElementById("sub").textContent="no data: "+e}}
document.querySelectorAll(".mode button").forEach(bt=>bt.onclick=()=>{mode=bt.dataset.m;document.querySelectorAll(".mode button").forEach(x=>x.classList.toggle("on",x==bt));last&&draw(last)});
document.getElementById("showstop").onchange=()=>last&&draw(last);
document.getElementById("sameaxis").onchange=()=>last&&draw(last);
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
    ap.add_argument("--since", default=time.strftime("%Y%m%d", time.gmtime()),
                    help="show runs whose folder name sorts at or after this (default: today, UTC)")
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args(argv)
    f = Follower(Path(args.paper_dir), args.run, args.since)
    f.start()
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(f)).serve_forever()


if __name__ == "__main__":
    main()
