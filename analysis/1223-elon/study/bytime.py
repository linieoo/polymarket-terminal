from trade import *
m=Model(T)
if __name__=='__main__':
    al=rows(m,first=14*86400)
    per=(('2025-11','2026-02'),('2026-02','2026-05'),('2026-05','2026-08'),('2026-08','2026-10'),('2026-10','2026-13'))
    k=lambda x: datetime.fromtimestamp(x['b'],NY).strftime('%Y-%m')
    for a,b in per+(('2025-11','2026-10'),):
        R=[x for x in al if a<=k(x)<b]; print('=====',a,'to before',b,len({x['slug'] for x in R}),'markets'); logs(R)
        for th in (.02,.03,.05): say(f'edge {th*100:.0f}c',buys(R,th))
        say('edge 3c weight .5',buys(R,.03,w=.5)); say('edge 3c only no',buys(R,.03,side='no')); say('edge 3c only yes',buys(R,.03,side='yes'))
