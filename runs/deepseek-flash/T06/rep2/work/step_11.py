code = r'''
import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx, warnings
warnings.filterwarnings('ignore')
exec(open('step_b.py').read().split("print('connected base")[0])
lim_df = pd.read_csv('limits.csv')
limits = {}
for _,r in lim_df.iterrows():
    kind, idx = r.branch_id.rsplit('_',1); idx=int(idx)
    n_, e_ = r.normal_mw, r.emergency_mw
    if r.branch_id=='line_17': n_, e_ = 460.121, 552.145
    limits[(kind,idx)] = (n_, e_)

def check(dc, verbose=True):
    P = BG + dc
    set_state(net)
    f = flows(net, P)
    worst = []
    ok=True
    for (t,i),v in f.items():
        L = limits[(t,i)][0]
        worst.append((abs(v)-L, t,i,v,L))
    worst.sort(reverse=True)
    if verbose:
        print('dc=',dc,'normal worst:')
        for w in worst[:5]: print('   ', w)
    if worst[0][0] > 1e-6: ok=False
    # n-1
    mx = -1e9
    for out in branches:
        if not connected(net,out): continue
        set_state(net,out)
        f = flows(net,P)
        for (t,i),v in f.items():
            if (t,i)==out: continue
            L = limits[(t,i)][1]
            if abs(v)-L > mx: mx = abs(v)-L; arg=((out,t,i,v,L))
    if verbose:
        print('   n-1 worst:', mx, arg)
    if mx>1e-6: ok=False
    set_state(net)
    return ok

for dc in [0, 257.41025, 300, 257.4, 257.5]:
    print('--- feasibility:', check(dc))

# linearity check for line_9
for dc in [0,100,257.41,500]:
    set_state(net); f=flows(net, BG+dc)
    print(dc, f[('line',9)], f[('line',13)], f[('line',17)])
'''
open('step_d.py','w').write(code)
exec(compile(code,'s','exec'))
