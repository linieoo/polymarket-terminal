for d in 480 60 -300 -600 -1200; do DELAY=$d python3 gviewe.py wn3.npz ge_$d.pkl alone 5 > ge_$d.log 2>&1; done; echo done > ge_done
