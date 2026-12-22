"""Morning report: v22 at its live settings on 95 days of past trades, three tests from kind to hard (data from nightchart.py)"""
import json, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as md
J=json.load(open("/tmp/nightchart.json")); t=pd.to_datetime(J["days"]); INK,MUT="#191919","#666666"
S=(("first","#257de0","First at every offer"),("late","#f47230","Always 2 seconds late"),("hardest","#00b894","Hardest test*"))
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11}); f,ax=plt.subplots(figsize=(10.4,5.9),dpi=200); f.patch.set_facecolor("white")
for k,c,n in S:
    y=np.cumsum(J["v22 "+k]); ax.plot(t,y,color=c,lw=2,solid_capstyle="round"); ax.scatter([t[-1]],[y[-1]],s=44,color=c,edgecolor="white",linewidth=2,zorder=3)
    ax.annotate(f"+${y[-1]:,.0f}",(t[-1],y[-1]),xytext=(10,6),textcoords="offset points",va="center",color=INK,fontweight="bold",fontsize=11.5); ax.annotate(n,(t[-1],y[-1]),xytext=(10,-9),textcoords="offset points",va="center",color=MUT,fontsize=10)
ax.set_yticks(range(0,20001,5000)); ax.hlines(range(0,20001,5000),t[0],t[-1],color="#e6e6e6",lw=.8,zorder=0); ax.set_axisbelow(True); [ax.spines[s].set_visible(False) for s in ("top","right","left","bottom")]; ax.tick_params(colors=MUT,length=0)
ax.yaxis.set_major_formatter(lambda v,_:f"${v:,.0f}"); ax.xaxis.set_major_formatter(md.DateFormatter("%-d %b")); ax.set_xticks(pd.to_datetime(["2026-09-17","2026-10-01","2026-10-15","2026-11-01","2026-11-15","2026-12-01","2026-12-15"])); ax.tick_params(axis="x",pad=8); ax.set_xlim(t[0]-pd.Timedelta("1D"),t[-1]+pd.Timedelta("24D")); ax.set_ylim(-600,20500)
f.text(.075,.945,"The calm rule (v22) on three months of real trades",fontsize=14.5,fontweight="bold",color=INK); f.text(.075,.9,"Total profit, fees paid, one $20 order on a side of a market, 17 September to 20 December 2026",fontsize=10.5,color=MUT)
f.text(.075,.035,"* Buys only right after somebody sold that side, at the usual spread above the price that person got, and two seconds late.\nPast trades still flatter: they only show offers a real trader wanted.",fontsize=9.3,color=MUT,linespacing=1.5)
f.subplots_adjust(left=.075,right=.985,top=.86,bottom=.165); f.savefig("/mnt/project-files/reports/2026-12-22/calm-rule-three-tests.png",facecolor="white"); print("ok")
