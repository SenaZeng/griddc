code = r'''
import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx, warnings
warnings.filterwarnings('ignore')
exec(open('step_b.py').read().split("print('connected base")[0])

limits = {}
for _,r in lim.iterrows():
    bid = r.branch_id
    kind, idx = bid.rsplit('_',1); idx=int(idx)
    n = r.normal_mw; e = r.emergency_mw
    if bid=='line_17': n, e = 460.121, 552.145
    limits[(kind,idx)] = (n,e)

cases = [None] + [b for b in branches if connected(net, b)]
print('num cases', len(cases))
lower = 0.0
upper = np.inf
binding=[]
rows=[]
for out in cases:
    set_state(net, out)
    fa = flows(net, BG)        # dc=0
    fb = flows(net, BG+1000.0) # dc=1000
    for (t,i) in branches:
        if out is not None and (t,i)==out: continue
        if fa[(t,i)] is None: continue
        a = fa[(t,i)]; b = (fb[(t,i)]-a)/1000.0
        L = limits[(t,i)][0] if out is None else limits[(t,i)][1]
        # |a + b*dc| <= L
        if abs(b) < 1e-12:
            lo, hi = (-np.inf, np.inf) if abs(a)<=L+1e-12 else (np.inf,-np.inf)
        else:
            r1 = (-L-a)/b; r2=(L-a)/b
            lo, hi = min(r1,r2), max(r1,r2)
        rows.append((str(out), t, i, a, b, L, lo, hi))
        if hi < upper:
            upper = hi; binding=[(str(out),t,i,a,b,L,lo,hi)]
        if lo > lower:
            pass
df = pd.DataFrame(rows, columns=['case','type','idx','a','b','L','lo','hi'])
print(df.sort_values('hi').head(15).to_string())
print('upper =', upper)
df.to_csv('constraints.csv', index=False)
'''
open('step_c.py','w').write(code)
exec(compile(code,'s','exec'))
