import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
base_load = net0.load.p_mw.values.copy(); C = gens.p_max_mw.sum()
sol = np.load('lp_sol.npz'); P = float(sol['P']); p = sol['p']; d=sol['d']; r=sol['r']
bnd = np.load('bounds.npz'); hi = bnd['hi']
rigid = float(hi.min())

def set_dispatch(net, total):
    for _, row in gens.iterrows():
        gid = row.gen_id; pw = row.p_max_mw / C * total
        if gid.startswith('sgen'): net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = pw
        elif gid.startswith('gen'): net.gen.at[int(gid.split('_')[1]), 'p_mw'] = pw

def check(pvec, label):
    worst = -1e9; worst_info=None
    for t in range(24):
        lam = prof.h.values[t]; Lt = lam*base_load.sum()
        net = pp.from_json('network.json')
        net.load.p_mw = base_load*lam
        if pvec[t] > 1e-9: pp.create_load(net, bus=22, p_mw=pvec[t])
        set_dispatch(net, Lt+pvec[t])
        pp.rundcpp(net)
        for _, row in lim.iterrows():
            typ, idx = row.branch_id.split('_'); idx=int(idx)
            f = net.res_line.at[idx,'p_from_mw'] if typ=='line' else net.res_trafo.at[idx,'p_hv_mw']
            m = abs(f)/row.normal_mw
            if m > worst: worst=m; worst_info=(t+1,row.branch_id,f,row.normal_mw)
    print(label, 'max |flow|/limit =', worst, worst_info)
    return worst

w1 = check(p, 'flexible')
w2 = check(np.full(24, rigid), 'rigid')
assert w1 <= 1+1e-9 and w2 <= 1+1e-9

# FIFO backlog simulation with deadline check
from collections import deque
q = deque(); ok=True
for t in range(24):
    if d[t]>1e-9: q.append([t, d[t]])
    need = r[t]
    while need > 1e-9:
        if not q: ok=False; break
        take = min(need, q[0][1]); q[0][1]-=take; need-=take
        if q[0][1] < 1e-9: q.popleft()
    for (ts, amt) in q:
        if t >= ts+4 and amt > 1e-7: ok=False; print('deadline violated', t+1, ts+1, amt)
print('FIFO feasible:', ok, 'remaining backlog:', sum(a for _,a in q))
print('d<=0.3P:', d.max() <= 0.3*P+1e-9, 'r<=0.15P:', r.max() <= 0.15*P+1e-9)
print('P =', P, 'rigid =', rigid)
ans = {"value": round(P,4), "rigid_value": round(rigid,4)}
json.dump(ans, open('answer.json','w'))
print(ans)