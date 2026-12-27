import sys; sys.path.insert(0,"/tmp")
from mkenv import args
base=dict(google=.6)
B=[("w1",dict(kinds="low",from_h=-24,to_h=0,edge_min=.08)),("w2",dict(kinds="high",sides="yes",from_h=8,to_h=12,cost_max=.35,edge_min=.02,edge_part=.2,usd=10,event_usd=40)),
("w3",dict(kinds="high",sides="no",from_h=8,to_h=12,edge_min=.04)),("w4",dict(kinds="high",from_h=-36,to_h=0,news="google",news_h=2))]
print("""# Bots of polysim-temps (data/temps.env on the server): the highest and lowest temperature of a day after weather models, see docs/temps.md.
# Holdings and cash live in data/paper-temps/telemetry.jsonl and survive restarts, forecasts and their errors in data/paper-temps/runs.
TEMPS_ARGS="""+args(B,base))
