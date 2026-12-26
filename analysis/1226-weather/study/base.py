import zstandard, json, re, collections, numpy as np, pandas as pd, datetime as dt, pickle, io, sys, time
from zoneinfo import ZoneInfo
RAW = "/home/user/wx/raw/"
Z = lambda f: zstandard.ZstdDecompressor().stream_reader(open(RAW + f, "rb")).read()
MON = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
def events():
    out = []
    for i, l in enumerate(Z("wx-events.jsonl.zst").splitlines()):
        e = json.loads(l); m = re.match(r"(highest|lowest)-temperature-in-(.+)-on-([a-z]+)-(\d+)-(\d{4})$", e["slug"])
        if not m: continue
        kind, city, mo, d, y = m.groups(); B = []; w = None
        for j, k in enumerate(e["markets"]):
            g = (k.get("groupItemTitle") or "").replace("−", "-").replace("º", "°"); u = "F" if "°F" in g else "C"; n = [int(x) for x in re.findall(r"(?<!\d)-?\d+", g.replace("°F", "").replace("°C", ""))]
            if "or below" in g or "or lower" in g: lo, hi = -999, n[0]
            elif "or higher" in g or "or above" in g: lo, hi = n[0], 999
            elif len(n) == 2: lo, hi = n[0], abs(n[1]) if n[0] >= 0 else n[1]
            elif len(n) == 1: lo = hi = n[0]
            else: lo = hi = None
            p = k.get("outcomePrices"); p = json.loads(p) if isinstance(p, str) else p
            if k.get("closed") and p and float(p[0]) > .99: w = j
            B.append((lo, hi, u))
        out.append(dict(i=i, slug=e["slug"], kind=kind, city=city, date=dt.date(int(y), MON[mo], int(d)), st=(e.get("stations") or [None])[0], nst=len(e.get("stations") or []), unit=B[0][2] if B else None, b=B, w=w, closed=e.get("closed"), start=e.get("startDate"), end=e.get("endDate"), vol=e.get("volume"), desc=e.get("description") or "", id=e["id"], src=e.get("resolutionSource")))
    return out
TZ = dict(EGLC="Europe/London", LFPB="Europe/Paris", RKSI="Asia/Seoul", LTAC="Europe/Istanbul", NZWN="Pacific/Auckland", VILK="Asia/Kolkata", EDDM="Europe/Berlin", LLBG="Asia/Jerusalem", RJTT="Asia/Tokyo", ZSPD="Asia/Shanghai", LIMC="Europe/Rome", LEMD="Europe/Madrid", EPWA="Europe/Warsaw", ZUCK="Asia/Shanghai", ZBAA="Asia/Shanghai", ZHHH="Asia/Shanghai", ZUUU="Asia/Shanghai", ZGSZ="Asia/Shanghai", UUWW="Europe/Moscow", LTFM="Europe/Istanbul", RKPK="Asia/Seoul", EHAM="Europe/Amsterdam", EFHK="Europe/Helsinki", OEJN="Asia/Riyadh", FACT="Africa/Johannesburg", ZGGG="Asia/Shanghai", ZSQD="Asia/Shanghai", OPKC="Asia/Karachi", WSSS="Asia/Singapore", WMKK="Asia/Kuala_Lumpur", RPLL="Asia/Manila", RCSS="Asia/Taipei", RCTP="Asia/Taipei", KLGA="America/New_York", KDAL="America/Chicago", KATL="America/New_York", KMIA="America/New_York", KORD="America/Chicago", KAUS="America/Chicago", KDEN="America/Denver", KBKF="America/Denver", KHOU="America/Chicago", KSEA="America/Los_Angeles", KLAX="America/Los_Angeles", KSFO="America/Los_Angeles", SBGR="America/Sao_Paulo", SAEZ="America/Argentina/Buenos_Aires", CYYZ="America/Toronto", MMMX="America/Mexico_City", MPMG="America/Panama", ZHCC="Asia/Shanghai")
CITY = {"london": "EGLC", "paris": "LFPB", "seoul": "RKSI", "ankara": "LTAC", "wellington": "NZWN", "lucknow": "VILK", "munich": "EDDM", "tel-aviv": "LLBG", "tokyo": "RJTT", "shanghai": "ZSPD", "milan": "LIMC", "madrid": "LEMD", "warsaw": "EPWA", "chongqing": "ZUCK", "beijing": "ZBAA", "wuhan": "ZHHH", "chengdu": "ZUUU", "shenzhen": "ZGSZ", "moscow": "UUWW", "istanbul": "LTFM", "busan": "RKPK", "amsterdam": "EHAM", "helsinki": "EFHK", "jeddah": "OEJN", "cape-town": "FACT", "guangzhou": "ZGGG", "qingdao": "ZSQD", "karachi": "OPKC", "singapore": "WSSS", "kuala-lumpur": "WMKK", "manila": "RPLL", "taipei": "RCSS", "nyc": "KLGA", "dallas": "KDAL", "atlanta": "KATL", "miami": "KMIA", "chicago": "KORD", "austin": "KAUS", "denver": "KDEN", "houston": "KHOU", "seattle": "KSEA", "los-angeles": "KLAX", "san-francisco": "KSFO", "sao-paulo": "SBGR", "buenos-aires": "SAEZ", "toronto": "CYYZ", "mexico-city": "MMMX", "panama-city": "MPMG", "zhengzhou": "ZHCC", "jinan": "ZSJN"}
TG = re.compile(r"\bT([01])(\d{3})([01])(\d{3})\b"); TB = re.compile(r"\s(M?\d{2})/(M?\d{2}|//)?(?=\s|$)")
def temp(raw):
    """(tenths of a degree C, exact?) of a report: the T group, else the body"""
    m = TG.search(raw.split("RMK", 1)[1]) if "RMK" in raw else None
    if m: return (-1 if m[1] == "1" else 1) * int(m[2]), True
    m = TB.search(raw.split("RMK", 1)[0]); return (None, False) if not m else ((-1 if m[1][0] == "M" else 1) * int(m[1].strip("M")) * 10, False)
def reports():
    """st, t (UTC s), v (tenths C), exact, typ (METAR, SPECI, ? unknown), seen (UTC s or 0)"""
    R = {}
    for l in Z("wx-asos.csv.zst").decode("utf-8", "replace").splitlines():
        s, t, _, raw = l.split(",", 3); v, x = temp(raw)
        if v is None: continue
        t = int(dt.datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()); R[s, t] = [s, t, v, x, "?", 0]
    for l in Z("wx-metar.jsonl.zst").splitlines():
        s, t, rec, seen, tv, typ, raw = json.loads(l); v, x = temp(raw)
        if v is None: continue
        o = R.get((s, t)); R[s, t] = [s, t, v, x, typ, seen]
    return pd.DataFrame(sorted(R.values()), columns="st t v exact typ seen".split())
half_up = lambda x: np.floor(np.asarray(x, float) + .5)
def value(tenths, unit):
    """whole degrees as the rules round them"""
    return half_up(np.asarray(tenths, float) / 10 if unit == "C" else np.asarray(tenths, float) * .18 + 32 + 1e-9)
def local_day(st, date):
    z = ZoneInfo(TZ[st]); a = dt.datetime(date.year, date.month, date.day, tzinfo=z); n = date + dt.timedelta(days=1); b = dt.datetime(n.year, n.month, n.day, tzinfo=z); return int(a.timestamp()), int(b.timestamp())
