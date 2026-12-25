# grid.sh TAPE MINUTESDIR OUT  : settings of one bot against each other
export PYTHONPATH=/home/user/polymarket-terminal/src; T=$1; cd $2; O=$3
base="sell_min=0 reserve=300 look_s=15"
B() { n=$1; shift; echo -n "$n "; for x in "$@" $base; do echo -n "$n.$x "; done; }
r18="usd=25 pay_min=5 markets=40 most=1 out=0.1"; r13="usd=25 markets=36"
run() { timeout 118 python3 ../grid.py $O-$1 $T -- $2 > $O-$1.txt 2>&1 & }
run 1 "$(B r13_40% $r13 back=0.4) $(B r18_20% $r18 back=0.2) $(B r18_30% $r18 back=0.3) $(B r18_40% $r18 back=0.4)"
run 2 "$(B r18_40%_from3 $r18 back=0.4 pay_min=3 markets=60) $(B r18_40%_from2 $r18 back=0.4 pay_min=2 markets=100) $(B r18_30%_from3 $r18 back=0.3 pay_min=3 markets=60) $(B r13_most1_out10 $r13 back=0.4 most=1 out=0.1)"
run 3 "$(B r13_most1_out20 $r13 back=0.4 most=1 out=0.2) $(B r13_50shares usd=50 markets=36 back=0.4) $(B r13_60markets usd=25 markets=60 back=0.4) $(B r13_vol500 $r13 back=0.4 volume_max=500)"
run 4 "$(B r13_vol2000 $r13 back=0.4 volume_max=2000) $(B r13_50% $r13 back=0.5) $(B r13_gap15 $r13 back=0.4 gap=1.5) $(B r13_30% $r13 back=0.3)"
wait; cat $O-?.txt | grep -v hours
