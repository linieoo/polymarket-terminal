"""what does Google's newest run say about the best wallets' buys?  gwho.py gv_X.pkl"""
from gtape import *
D,PM,Q,q,P,W,T=tape(ARG[1],30); T["wallet"]=T.wallet.astype(str); T["usd"]=(T.c*T["size"]).astype(float); T["mi"]=((T.ts%3600)//60); T["gown"]=T.own-T.c; T["gmid"]=T.mid-T.c
def one(x,nm):
    w=x.usd.clip(upper=100); a=lambda v:np.average(v,weights=w); print(f"{nm:46s} n {len(x):5d} paid {a(x.c):.2f} won {a(x.won):.2f} | market's middle {a(x.mid):.2f} Google alone {a(x.own):.2f} mixed {a(x.p):.2f} | return {100*(x.e/x.c*w).sum()/w.sum():+.0f}% | Google says cheap by 3c+ in {100*np.average(x.gown>.03,weights=w):.0f}%, those return {100*(x.e/x.c*w)[x.gown>.03].sum()/max(w[x.gown>.03].sum(),1e-9):+.0f}%, the rest {100*(x.e/x.c*w)[x.gown<=.03].sum()/max(w[x.gown<=.03].sum(),1e-9):+.0f}%")
G=T[T.p.notna()]
for w,nm in (("93dd5294fb","93dd Yes highs"),("a3f0b63cc3","a3f0 No highs"),("6cd2a3a016","6cd2 lows"),("eb1b3ef272","eb1b"),("65f7226a82","65f7"),("0a0c42f6b1","0a0c")):
    x=G[G.wallet.str.contains(w)]
    if len(x)<20: print(nm,"only",len(x)); continue
    one(x,nm)
    for n,a,b in PER:
        y=x[(x.date>=a)&(x.date<b)]
        if len(y)>20: one(y,"    "+n)
one(G[(G.kind=="high")&(G.c>.05)&(G.c<.95)],"everybody, highs"); one(G[(G.kind=="lowe")&(G.c>.05)&(G.c<.95)],"everybody, lows")
