import numpy as np, pandas as pd, pandapower as pp, networkx as nx, json, itertools

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
factors = prof.sort_values('hour')['h'].to_numpy()
T = len(factors)
P = 157.3
total_cap = gens.p_max_mw.sum()
L0 = net.load.p_mw.sum()

# map generators
cap_gen = {}; cap_sgen = {}
for _, r in gens.iterrows():
    kind, idx = r.gen_id.rsplit('_', 1); idx = int(idx)
    if kind == 'gen': cap_gen[idx] = r.p_max_mw
    elif kind == 'sgen': cap_sgen[idx] = r.p_max_mw
    elif kind == 'ext_grid': pass
for i in net.gen.index: net.gen.at[i,'p_mw'] = 0.0
for i in net.sgen.index: net.sgen.at[i,'p_mw'] = 0.0
dc_idx = pp.create_load(net, bus=7, p_mw=0.0, scaling=1.0)
base_load_idx = [i for i in net.load.index if i != dc_idx]

branches = []
for _, r in lim.iterrows():
    kind, idx = r.branch_id.rsplit('_',1)
    branches.append((kind, int(idx), r.normal_mw, r.emergency_mw))

def set_state(factor, p):
    L = factor*L0 + p
    for i in net.load.index:
        if i != dc_idx: net.load.at[i,'scaling'] = factor
    net.load.at[dc_idx,'p_mw'] = p
    for i, c in cap_gen.items(): net.gen.at[i,'p_mw'] = c/total_cap*L
    for i, c in cap_sgen.items(): net.sgen.at[i,'p_mw'] = c/total_cap*L

def get_flows():
    f = {}
    for kind, idx, n, e in branches:
        if kind=='line': f[(kind,idx)] = net.res_line.at[idx,'p_from_mw']
        else: f[(kind,idx)] = net.res_trafo.at[idx,'p_hv_mw']
    return f

def connected(out=None):
    G = nx.Graph(); G.add_nodes_from(net.bus.index)
    for i in net.line.index:
        if not net.line.at[i,'in_service']: continue
        if out==('line',i): continue
        G.add_edge(net.line.at[i,'from_bus'], net.line.at[i,'to_bus'])
    for i in net.trafo.index:
        if not net.trafo.at[i,'in_service']: continue
        if out==('trafo',i): continue
        G.add_edge(net.trafo.at[i,'hv_bus'], net.trafo.at[i,'lv_bus'])
    return nx.is_connected(G)

def run(factor, p, out=None):
    if out is not None:
        kind, idx = out
        net.line.at[idx,'in_service'] = False if kind=='line' else net.line.at[idx,'in_service']
        if kind=='trafo': net.trafo.at[idx,'in_service'] = False
    set_state(factor, p)
    pp.rundcpp(net)
    f = get_flows()
    if out is not None:
        kind, idx = out
        if kind=='line': net.line.at[idx,'in_service'] = True
        else: net.trafo.at[idx,'in_service'] = True
    return f

keys = [(k,i) for k,i,_,_ in branches]
# base case
A0 = run(1.0, 0.0); B0 = run(0.0, 1.0); Z0 = run(0.0,0.0)
assert max(abs(Z0[k]) for k in keys) < 1e-8
# linearity check
test = run(0.7, 100.0)
err = max(abs(test[k] - 0.7*A0[k] - 100*B0[k]) for k in keys)
print('base linearity err', err)

topos = [('base', None, A0, B0)]
skipped = []
for k,i,n,e in branches:
    if not connected((k,i)):
        skipped.append(f'{k}_{i}'); continue
    A = run(1.0,0.0,(k,i)); B = run(0.0,1.0,(k,i))
    t = run(0.7,100.0,(k,i))
    err = max(abs(t[kk] - 0.7*A[kk] - 100*B[kk]) for kk in keys if kk!=(k,i))
    assert err < 1e-6, (k,i,err)
    topos.append((f'{k}_{i}', (k,i), A, B))
print('skipped islanding outages:', skipped)
print('num topos', len(topos))

# hourly feasible p intervals
lo = np.full(T, 0.0); hi = np.full(T, np.inf)
binding = []
for t in range(T):
    fac = factors[t]
    for name, out, A, B in topos:
        for k,i,n,e in branches:
            if out==(k,i): continue
            limit = n if out is None else e
            a = fac*A[(k,i)]; b = B[(k,i)]
            # |a + b p| <= limit
            if abs(b) < 1e-12:
                if abs(a) > limit + 1e-9:
                    print('INFEASIBLE fixed', t, name, k, i, a, limit)
                    lo[t] = 1; hi[t] = -1
                continue
            p1 = (-limit - a)/b; p2 = (limit - a)/b
            l, h = min(p1,p2), max(p1,p2)
            if l > lo[t]: lo[t] = l
            if h < hi[t]: hi[t] = h
    if lo[t] > hi[t]: print('hour', t, 'empty interval', lo[t], hi[t])

np.savez('intervals.npz', lo=lo, hi=hi, factors=factors)
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
print('hours with lo>0:', np.sum(lo>1e-9), 'hours with hi<P:', np.sum(hi<P))
print('hi min hour', np.argmin(hi), hi.min(), 'lo max hour', np.argmax(lo), lo.max())
json.dump({'P':P,'T':T,'total_cap':total_cap,'L0':L0}, open('meta.json','w'))