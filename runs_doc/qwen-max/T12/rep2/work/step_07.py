import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv').sort_values('hour')['h'].values
P = 157.3; D = 6; REC = 0.15
T = len(prof)
C = gens.p_max_mw.sum()
L0 = net0.load.p_mw.sum()
share = dict(zip(gens.gen_id, gens.p_max_mw / C))
DC_BUS = 7

def branch_key(bid):
    kind, idx = bid.rsplit('_',1); return kind, int(idx)

def set_injections(net, h, pdc, dc_idx):
    tot = L0*h + pdc
    for gid, s in share.items():
        kind, idx = branch_key(gid)
        if kind == 'gen': net.gen.at[idx,'p_mw'] = s*tot
        elif kind == 'sgen': net.sgen.at[idx,'p_mw'] = s*tot
    net.load.loc[net0.load.index,'p_mw'] = net0.load.p_mw.values * h
    net.load.at[dc_idx,'p_mw'] = pdc

def flows(net):
    pp.rundcpp(net)
    f = []
    for bid in limits.branch_id:
        kind, idx = branch_key(bid)
        if kind=='line': f.append(net.res_line.at[idx,'p_from_mw'])
        else: f.append(net.res_trafo.at[idx,'p_hv_mw'])
    return np.array(f)

bids = list(limits.branch_id)
norm = limits.normal_mw.values; emer = limits.emergency_mw.values

def connected_without(bid):
    G = nx.Graph(); G.add_nodes_from(net0.bus.index)
    for i,row in net0.line.iterrows():
        if row.in_service: G.add_edge(row.from_bus,row.to_bus)
    for i,row in net0.trafo.iterrows():
        if row.in_service: G.add_edge(row.hv_bus,row.lv_bus)
    kind, idx = branch_key(bid)
    if kind=='line': r = net0.line.loc[idx]; u,v = r.from_bus,r.to_bus
    else: r = net0.trafo.loc[idx]; u,v = r.hv_bus,r.lv_bus
    if G.has_edge(u,v): G.remove_edge(u,v)
    return nx.is_connected(G)

topos = [('base', None)] + [(b, b) for b in bids if connected_without(b)]
results = {}
for name, outage in topos:
    net = copy.deepcopy(net0)
    dc_idx = pp.create_load(net, DC_BUS, p_mw=0.0)
    if outage is not None:
        kind, idx = branch_key(outage)
        if kind=='line': net.line.at[idx,'in_service']=False
        else: net.trafo.at[idx,'in_service']=False
    set_injections(net, 1.0, 0.0, dc_idx); f0 = flows(net)
    set_injections(net, 1.0, 1.0, dc_idx); f1 = flows(net)
    results[name] = (f0, f1-f0)

lo = np.zeros(T); hi = np.full(T, np.inf)
for t in range(T):
    h = prof[t]
    for name,(f0,sl) in results.items():
        lim = norm if name=='base' else emer
        a = h*f0
        for j,bid in enumerate(bids):
            if name!='base' and bid==name: continue
            L = lim[j]; b = sl[j]; aa = a[j]
            if abs(b) < 1e-12:
                if abs(aa) > L + 1e-7: lo[t]=1; hi[t]=-1
                continue
            l1 = (-L-aa)/b; l2 = (L-aa)/b
            lo[t] = max(lo[t], min(l1,l2)); hi[t] = min(hi[t], max(l1,l2))
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
print('hours lo>0:', int(np.sum(lo>1e-6)), 'hours hi<P:', int(np.sum(hi<P)), 'empty:', int(np.sum(lo>hi)))
print('P=',P,'P*1.15=',P*1.15, 'max lo:', lo.max())
np.savez('intervals.npz', lo=lo, hi=hi, prof=prof)
np.savez('topo_flows.npz', **{f'{k}__f0':v[0] for k,v in results.items()}, **{f'{k}__sl':v[1] for k,v in results.items()})
json.dump({'topos':[t[0] for t in topos],'bids':bids}, open('topo_meta.json','w'))
idx = np.argsort(hi)[:10]
print('tightest hi hours (1-based):', [(int(i+1), round(hi[i],3), round(prof[i],4)) for i in idx])
idx2 = np.argsort(-lo)[:10]
print('largest lo hours:', [(int(i+1), round(lo[i],3)) for i in idx2])