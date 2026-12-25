# grid.sh TAPE MINUTESDIR OUT  : settings of one bot against each other
export PYTHONPATH=/home/user/polymarket-terminal/src; T=$1; cd $2; O=$3
base="sell_min=0 look_s=15"
B() { n=$1; shift; echo -n "$n "; for x in "$@" $base; do echo -n "$n.$x "; done; }
r18="usd=25 pay_min=5 markets=40 most=1 out=0.1"; r13="usd=25 markets=36 reserve=300"
run() { timeout 118 python3 ../grid.py $O-$1 $T -- $2 > $O-$1.txt 2>&1 & }
run 1 "$(B r13_50%_vol2000 $r13 back=0.5 volume_max=2000) $(B r13_40%_vol2000 $r13 back=0.4 volume_max=2000)"
run 2 "$(B 300_12markets usd=25 back=0.4 volume_max=2000 bankroll=300 markets=12 reserve=100) $(B 300_36markets usd=25 back=0.4 volume_max=2000 bankroll=300 markets=36 reserve=100)"
run 3 "$(B 300_20sh_24m usd=20 back=0.4 volume_max=2000 bankroll=300 markets=24 reserve=100) $(B 300_20sh_50%_24m usd=20 back=0.5 volume_max=2000 bankroll=300 markets=24 reserve=100)"
run 4 "$(B 3000_100sh usd=100 back=0.4 volume_max=2000 bankroll=3000 markets=36 reserve=900) $(B 3000_50sh_60m usd=50 back=0.4 volume_max=2000 bankroll=3000 markets=60 reserve=900)"
wait; cat $O-?.txt | grep -v hours
