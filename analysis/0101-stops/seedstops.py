"""On the server, once, before the recorder runs with the new code: the exact times of the stops of December and of 1 January, for the
dashboard's stripes.   seedstops.py data/exchange.json
Reads five recorded hours (about 12 s each): a stop is a pause of 30 s or more between two trades while the recorder's line was up."""
import io, json, re, sys
from pathlib import Path
import zstandard
from concurrent.futures import ProcessPoolExecutor
HOURS = {"20261216-15": "", "20261217-15": "Scheduled work", "20261218-15": "Scheduled work", "20261219-11": "Scheduled work", "20261221-15": "Scheduled work"}
TRADE = re.compile(rb'"timestamp":"(\d+)","event_type":"last_trade_price"')
KNOWN = [[1798777705972, 1798778581305, "We are having issue with Polygon"]]
def stops(hour):
    out = []
    for p in sorted(Path("data/raw").glob(f"market-{hour}*.pack.zst")):
        last = seen = 0; d = zstandard.ZstdDecompressor(max_window_size=1 << 27)
        with open(p, "rb") as fh:
            for l in io.BufferedReader(d.stream_reader(fh, read_across_frames=True), 1 << 20):
                for t in map(int, TRADE.findall(l)):
                    seen += 1
                    if last and t - last >= 30_000: out.append([last, t])
                    last = max(last, t)
        print(hour, p.name, seen, "trades", [[a, (b - a) / 1000] for a, b in out], flush=True)
    return hour, out
if __name__ == "__main__":
    out = Path(sys.argv[1])
    if out.exists(): sys.exit(f"{out} exists already: nothing done")
    with ProcessPoolExecutor(2) as ex: got = list(ex.map(stops, HOURS))
    rows = []
    for a, b, name in sorted([[a, b, HOURS[h]] for h, xs in got for a, b in xs if a != 1797609002350] + KNOWN):  # (18 Dec 15:50: no message at all, our line)
        if rows and a == rows[-1][1]: rows[-1][1] = b  # one trade at the restart, then two minutes for resting orders only: one stop
        else: rows.append([a, b, name])
    out.write_text(json.dumps({"ts": 0, "why": "exchange_unknown", "notices": [], "stops": rows})); print(out.read_text())
