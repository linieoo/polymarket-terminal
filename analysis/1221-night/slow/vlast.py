"""A slow bot for the last hours before noon New York time (above / between), exactly as slow.py would trade it."""
import vsim
from vsim import run, show
for nm,a in {"1-3h e1 cap10":(.01,.5,.98,1,3,10.),"1-3h e1 cap25":(.01,.5,.98,1,3,25.),"1-3h e1 nocap":(.01,.5,.98,1,3,1e9),"1-3h e2 cap25":(.02,.5,.98,1,3,25.),"1-3h e0 cap25":(0.,.5,.98,1,3,25.),"1-3h e1 cap25 .6-.95":(.01,.6,.95,1,3,25.),"3-6h e1 cap25":(.01,.5,.98,3,6,25.),"0.25-1h e1 cap25":(.01,.5,.98,.25,1,25.),"1-4h e1 cap25":(.01,.5,.98,1,4,25.),"1-2h e1 cap25":(.01,.5,.98,1,2,25.),"2-3h e1 cap25":(.01,.5,.98,2,3,25.)}.items(): show(nm,*run(*a))
