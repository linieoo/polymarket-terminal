#!/bin/bash
# RUNS.npz NAME MODES: curves and days for looks at 0, 15, 30 and 45 minutes past every local hour, four at a time
for q in 0 15 30 45; do python3 gcurve.py $1 $2_$q $q > $2_$q.log 2>&1 & done; wait; grep -h "mean error" $2_0.log
for m in $3; do for q in 0 15 30 45; do python3 gday.py $2_$q dayg_$2_${m%%=*}_$q.pkl $m > dayg_$2_${m%%=*}_$q.log 2>&1 & done; wait; grep -v Warn dayg_$2_${m%%=*}_15.log | cut -c1-700; done
