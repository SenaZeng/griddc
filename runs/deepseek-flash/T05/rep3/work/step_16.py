import json, pickle, numpy as np
st=pickle.load(open('state.pkl','rb')); data=st['data']; lim=st['lim']; topos=st['topos']
# precise bound
best=None
for k in topos:
    fa,fb=data[k]
    for b in fa:
        a=fa[b]; c=fb[b]-fa[b]
        L=lim[lim.branch_id==b].iloc[0].normal_mw if k is None else lim[lim.branch_id==b].iloc[0].emergency_mw
        if c>1e-12:
            P=(L-a)/c
        elif c<-1e-12:
            P=(-L-a)/c
        else: continue
        if P>=0 and (best is None or P<best[0]): best=(P,b,k)
print(repr(best))
Pmax=best[0]
# all constraints at ≥0.999
hits=[]
for k in topos:
    fa,fb=data[k]
    for b in fa:
        f=fa[b]+(fb[b]-fa[b])*Pmax
        L=lim[lim.branch_id==b].iloc[0].normal_mw if k is None else lim[lim.branch_id==b].iloc[0].emergency_mw
        if abs(f)/L>=0.999-1e-9: hits.append((b,k,abs(f)/L))
print(hits)
print('gen ratio', (st['Ltot']+Pmax)/st['Pt'])
ans={"constraints":[{"branch":b,"outage":k} for b,k,_ in hits]}
json.dump(ans, open('answer.json','w'), indent=1)
print(json.dumps(ans))