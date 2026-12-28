import gzip, json, time
D = "/home/user/live28/twins/"; R = [json.loads(x) for x in gzip.open(D + "telemetry.jsonl.gz", "rt")]; ny = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t - 5 * 3600))
S = {(r["bot_id"], r["asset"]): r for r in R if r["type"] == "settlement"}; F = [r for r in R if r["type"] == "fill" and r["market_info"].get("kind", r["market_info"].get("series", "")) is not None]
print(F[0]["market_info"]); print({k: v for k, v in F[0].items() if k != "market_info"})
for r in F:
    m = r["market_info"]
    if "rain" in json.dumps(m).lower() and r["bot_id"] in ("q1", "q5", "q7", "q8"): s = S.get((r["bot_id"], r["asset"])); print(ny(r["ts"] / 1000), r["bot_id"], r["side"], "yes" if r["asset"] == m["yes"] else "no", round(r["price_u"] / 1e6, 3), "x", round(r["size_u"] / 1e6, 1), "fair", r.get("fair"), "edge", r.get("edge"), "left", r.get("left_h"), "|", m.get("name"), m.get("event"), "|", ("payout " + str(s["payout"]) + " at " + ny(s["ts"] / 1000)) if s else "open")
