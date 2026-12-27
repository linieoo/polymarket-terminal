W8="KLGA,KORD,KDAL"; O8="KATL,KAUS,KDEN,KHOU,KLAX,KMIA,KSEA,KSFO"
base=dict(kalshi=1,kinds="high",without=W8,from_h=-11,to_h=13,edge_min=.04,event_usd=100)
fresh=dict(lasting=0,to_h=17,pause_h="5-9")
B=[("k1",{}),("k2",fresh),("k3",fresh|dict(trust=1.4,edge_min=.07,usd=50,event_usd=200)),("k4",dict(sides="yes",cost_max=.2,usd=10,to_h=17,event_usd=40)),("k5",dict(kinds="low",without="KLGA",sides="yes",to_h=5,wide=.5)),
("k6",dict(exit_edge=.03)),("k7",dict(edge_min=.07,usd=50,event_usd=200)),("k8",fresh|dict(without=O8)),("k9",dict(from_h=9,to_h=17,edge_min=.05)),("k10",dict(trust=1.4,lasting=.4))]
def args(B,base): return " ".join(f"--bot {b}"+"".join(f" --param {b}.{k}={v}" for k,v in (base|p).items()) for b,p in B)
if __name__=="__main__":
    import sys
    print("""# Bots of polysim-kalshi (data/kalshi.env on the server): they follow Kalshi's prices in the temperature markets of US cities, see docs/temps.md.
# Holdings and cash live in data/paper-kalshi/telemetry.jsonl and survive restarts, Kalshi's usual difference to the airports' reports in data/paper-kalshi/kalshi.json.
KALSHI_ARGS="""+args(B,base))
