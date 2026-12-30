"""On the server in ~/polymarket-terminal, read only:  page.py OUT.json.gz     what the dashboard shows now: every bot's numbers, and the lines of the bots that run"""
import base64, gzip, json, sys, time, urllib.request
env = dict(x.replace("export ", "").strip().split("=", 1) for x in open("/root/.polysim-dash.env") if "=" in x and not x.startswith("#")); login = ":".join(env[k].strip("'\"") for k in ("POLYSIM_DASH_USER", "POLYSIM_DASH_PASS"))
d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + base64.b64encode(login.encode()).decode()}), timeout=120)); run = set(d["running"])
flat = lambda b: {k: v for k, v in b.items() if not isinstance(v, (list, dict)) and k != "desc"}
S = d.get("series"); S = {b: v for b, v in S.items() if b in run} if isinstance(S, dict) else S
json.dump({"at": time.time(), "running": d["running"], "runs": d.get("runs"), "refills": d.get("refills"), "bots": [flat(b) for b in d["bots"]], "series": S}, gzip.open(sys.argv[1], "wt"))
print(len(d["bots"]), "bots,", len(run), "running, series", type(S).__name__, len(S) if S else 0, "| keys", list(d)[:20])
