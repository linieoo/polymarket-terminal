"""Which markets of an event contain each other ("above 5" and "above 6", "by January" and "by March")?   nested(event) -> [(easier market, harder market), ...], neighbours only, and the kind"""
import re
from datetime import datetime
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}; MONTHS |= {k[:3]: v for k, v in list(MONTHS.items())}; MONTHS["sept"] = 9
NUM = r"[-−]?\$?\s?(\d[\d,]*\.?\d*)\s?(k|m|b|t|bn|mm|million|billion|trillion|%)?"
UP = re.compile(r"(above|over|at least|more than|greater than|≥|>=?|higher than|or more|or higher|or above|or greater|\+\s*$|\d\s?[kmbt%]?\+)", re.I); DOWN = re.compile(r"(below|under|less than|fewer than|≤|<=?|lower than|or less|or lower|or fewer|or below|at most)", re.I); RANGE = re.compile(r"\d\s?[kmbt%]?\s?(-|–|—|to|and|between)\s?\$?\d", re.I)
SIZE = {"k": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9, "t": 1e12, "trillion": 1e12}
def date_of(s):
    m = re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(20\d\d))?", s, re.I)
    return (int(m.group(3) or 0), MONTHS[m.group(1).lower()], int(m.group(2))) if m else None
def value(s):
    m = re.search(NUM, s, re.I)
    if not m: return None
    v = float(m.group(1).replace(",", "") or 0) * SIZE.get((m.group(2) or "").lower(), 1); return -v if re.match(r"\s*[-−]", s[m.start():]) else v
def nested(title, names, start=None):
    """names: one per market. -> kind, markets from the easiest to the hardest"""
    t = title or ""; N = [n or "" for n in names]
    if len(N) < 2: return None, []
    if re.search(r"\((january|february|march|april|may|june|july|august|september|october|november|december)\s+\d+\s*[-–]", t, re.I) or re.search(r"^how many", t, re.I) and not any(UP.search(n) for n in N[:-1]): return None, []      # a week's days one by one; counts one by one
    if re.search(r"\bby\b\s*(\.\.\.|…|\?|_)|\bby\b.*\?|before", t, re.I) and all(date_of(n) for n in N) and not any(UP.search(n) or DOWN.search(n) for n in N):
        D = [date_of(n) for n in N]; y = [d[0] for d in D]; base = min([d[0] for d in D if d[0]], default=0) or (start.year if start else 2026); full = [(d[0] or (base if not start or (d[1], d[2]) >= (start.month, start.day) else base + 1), d[1], d[2]) for d in D]
        if len(set(full)) == len(full): return "date", sorted(range(len(N)), key=lambda i: full[i], reverse=True)
    up = [i for i, n in enumerate(N) if UP.search(n) and not DOWN.search(n) and not RANGE.search(n) and value(n) is not None and not date_of(n)]; down = [i for i, n in enumerate(N) if DOWN.search(n) and not UP.search(n) and not RANGE.search(n) and value(n) is not None and not date_of(n)]
    if len(up) >= 2 and len(up) >= len(N) - 1 and len({value(N[i]) for i in up}) == len(up): return "above", sorted(up, key=lambda i: value(N[i]))
    if len(down) >= 2 and len(down) >= len(N) - 1 and len({value(N[i]) for i in down}) == len(down): return "below", sorted(down, key=lambda i: -value(N[i]))
    if re.search(r"above|over|reach|hit|at least|exceed|or more|or higher", t, re.I) and not RANGE.search(" ".join(N)) and all(re.fullmatch(r"\s*[↑$€£]?\s*" + NUM + r"\s*\+?\s*", n, re.I) for n in N) and len({value(n) for n in N}) == len(N): return "above?", sorted(range(len(N)), key=lambda i: value(N[i]))
    return None, []
