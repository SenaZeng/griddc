import numpy as np, pandapower as pp, pandas as pd, copy, json, time

sol = np.load('lp_solution.npz'); dt, rt, p, alpha = sol['dt'], sol['rt'], sol['p'], float(sol['alpha'])
T = len(p); D = 6; P = 157.3

# FIFO simulation: backlog of (vintage, amount)
from collections import deque
backlog = deque(); ok = True
for t in range(T):
    if dt[t] > 1e-9: backlog.append([t, dt[t]])
    rem = rt[t]
    while rem > 1e-9 and backlog:
        v, amt = backlog[0]
        take = min(amt, rem)
        backlog[0][1] -= take; rem -= take
        if backlog[0][1] < 1e-9: backlog.popleft()
    # deadline check: vintage v must be done by end of hour v+D
    for v, amt in backlog:
        if t >= v + D and amt > 1e-7:
            ok = False; print('DEADLINE VIOLATION', t, v, amt)
print('FIFO feasible:', ok, 'leftover at end:', sum(a for _,a in backlog))

# full security verification with rundcpp
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv').sort_values('hour')['h'].values
C = gens.p_max_mw.sum(); L0 = net0.load.p_mw.sum()
share = dict(zip(gens.gen_id, gens.p_max_mw/C))
def bk(bid): k,i = bid.rsplit('_',1); return k,int(i)
bids = list(limits.branch_id); norm = limits.normal_mw.values; emer = limits.emergency_mw.values
meta = json.load(open('topo_meta.json')); topos = meta['topos']

net = copy.deepcopy(net0)
dc_idx = pp.create_load(net, 7, p_mw=0.0)
worst = 0.0; t0 = time.time()
for t in range(T):
    h = prof[t]; tot = L0*h + p[t]
    for gid,s in share.items():
        k,i = bk(gid)
        if k=='gen': net.gen.at[i,'p_mw'] = s*tot
        elif k=='sgen': net.sgen.at[i,'p_mw'] = s*tot
    net.load.loc[net0.load.index,'p_mw'] = net0.load.p_mw.values*h
    net.load.at[dc_idx,'p_mw'] = p[t]
    for name in topos:
        net.line.in_service = True; net.trafo.in_service = True
        if name != 'base':
            k,i = bk(name)
            if k=='line': net.line.at[i,'in_service']=False
            else: net.trafo.at[i,'in_service']=False
        pp.rundcpp(net)
        f = np.array([net.res_line.at[bk(b)[1],'p_from_mw'] if bk(b)[0]=='line' else net.res_trafo.at[bk(b)[1],'p_hv_mw'] for b in bids])
        lim = norm if name=='base' else emer
        for j,b in enumerate(bids):
            if name!='base' and b==name: continue
            ratio = abs(f[j])/lim[j]
            worst = max(worst, ratio)
            if ratio > 1+1e-6: print('VIOLATION', t+1, name, b, f[j], lim[j])
    # balance check ext_grid
print('worst loading ratio:', worst, 'time:', round(time.time()-t0,1),'s')
print('alpha:', alpha)