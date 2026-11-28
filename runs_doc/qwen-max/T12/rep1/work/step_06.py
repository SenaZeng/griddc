import numpy as np, pandas as pd
d = np.load('affine.npz', allow_pickle=True)
limits = pd.read_csv('limits.csv')
prof = d['prof']; P=157.3; T=len(prof)
normal = limits.normal_mw.values; emerg = limits.emergency_mw.values
u0,v0 = d['u_base'], d['v_base']
U,V = d['u_cont'], d['v_cont']
valid = d['valid']
bid_index = {b:i for i,b in enumerate(limits.branch_id)}

lo = np.full(T, 0.0); hi = np.full(T, np.inf)
binding = {}
def apply(u,v,lim,t,f,tag):
    global lo,hi
    for l in range(len(lim)):
        if np.isnan(u[l]) or np.isnan(v[l]): continue
        c = f*u[l]; k=v[l]; L=lim[l]
        if abs(k)<1e-12:
            if abs(c)>L+1e-9:
                print('INFEASIBLE fixed flow', t, tag, l, c, L)
            continue
        a1=(-L-c)/k; a2=(L-c)/k
        lnew,hnew = min(a1,a2),max(a1,a2)
        if lnew>lo[t]: lo[t]=lnew; binding[(t,'lo')]=(tag,l)
        if hnew<hi[t]: hi[t]=hnew; binding[(t,'hi')]=(tag,l)

for t in range(T):
    f=prof[t]
    apply(u0,v0,normal,t,f,'base')
    for j,ot in enumerate(valid):
        mask_lim = emerg.copy()
        # outaged branch excluded via NaN flows already
        apply(U[j],V[j],mask_lim,t,f,ot)

print('any lo>hi?', np.any(lo>hi))
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
print('hours where hi<P:', np.sum(hi<P), 'hours where lo>P:', np.sum(lo>P))
np.savez('intervals.npz', lo=lo, hi=hi)
for t in range(T):
    if hi[t]<P or lo[t]>P:
        print(t+1, round(prof[t],4), round(lo[t],3), round(hi[t],3), binding.get((t,'lo')), binding.get((t,'hi')))