import pickle
st=pickle.load(open('state.pkl','rb')); data=st['data']; lim=st['lim']; topos=st['topos']
mx=0; bad=[]
for k in topos:
    fa,fb=data[k]
    for b in fa:
        L=lim[lim.branch_id==b].iloc[0].normal_mw if k is None else lim[lim.branch_id==b].iloc[0].emergency_mw
        r=abs(fa[b])/L
        if r>mx: mx=r; info=(b,k,r)
        if r>1: bad.append((b,k,r))
print('max at Pdc=0:', mx, info, 'violations', bad)
# also check lower-bound directions to be safe: min of |flow| crossing at P<=0 
# report sorted list of all upper bounds <200
ubs=[]
for k in topos:
    fa,fb=data[k]
    for b in fa:
        c=fb[b]-fa[b]; L=lim[lim.branch_id==b].iloc[0].normal_mw if k is None else lim[lim.branch_id==b].iloc[0].emergency_mw
        if c>1e-12: P=(L-fa[b])/c
        elif c<-1e-12: P=(-L-fa[b])/c
        else: continue
        ubs.append((P,b,k))
ubs.sort()
print(ubs[:5])