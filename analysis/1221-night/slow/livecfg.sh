R='"new":1,"q0":0.15,"q1":0.95'
j(){ echo "{$R,$1}"; echo "{$R,$1,\"late\":1}"; echo "{$R,$1,\"opp\":0.01}"; }
if [ "$1" = a ]; then mapfile -t X < <(j '"lam":0,"quiet":0.04,"busy":0.04,"yt":-0.01'; j '"lam":0.5,"quiet":0.03,"busy":0.03,"yt":-0.01'; j '"lam":0.5,"quiet":0.02,"busy":0.02,"yt":-0.01'); else mapfile -t X < <(j '"lam":1,"quiet":0.02,"busy":0.02,"yt":0,"usd":50'; j '"lam":1,"quiet":0.02,"busy":0.02,"yt":-0.01'; j '"lam":1,"quiet":0.03,"busy":0.03,"yt":0'); fi
timeout 118 python3 calm2.py "${X[@]}"
