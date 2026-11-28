code = r'''
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
Ptot = gens.p_max_mw.sum()
L = net0.load.p_mw.sum()*h

# map gen rows to element tables
gmap = {}
for _,r in gens.iterrows():
    kind, idx = r.gen_id.rsplit('_',1)
    gmap[r.gen_id] = (kind, int(idx), r.p_max_mw)

def flows(Pdc, outage=None):
    net = copy.deepcopy(net0)
    net.load.p_mw = net0.load.p_mw * h
    net.load.scaling = 1.0
    pp.create_load(net, bus=1, p_mw=Pdc, q_mvar=0.0)
    scale = (L + Pdc)/Ptot
    for gid,(kind,idx,pmax) in gmap.items():
        if kind in ('gen','sgen'):
            net[kind].loc[idx,'p_mw'] = pmax*scale
            net[kind].loc[idx,'scaling'] = 1.0
    if outage is not None:
        kind, idx = outage.rsplit('_',1)
        net[kind].loc[int(idx),'in_service'] = False
    pp.rundcpp(net)
    f = {}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.loc[i,'p_from_mw']
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.loc[i,'p_hv_mw']
    return f, net.res_ext_grid.p_mw.sum(), scale

# connectivity graph
G = nx.Graph()
G.add_nodes_from(net0.bus.index)
for _,r in limits.iterrows():
    G.add_edge(int(r.from_bus), int(r.to_bus), key=r.branch_id)
assert nx.is_connected(G)

cases = [None]
skipped = []
for bid in limits.branch_id:
    kind, idx = bid.rsplit('_',1); idx=int(idx)
    if kind=='line':
        u,v = int(net0.line.loc[idx,'from_bus']), int(net0.line.loc[idx,'to_bus'])
    else:
        u,v = int(net0.trafo.loc[idx,'hv_bus']), int(net0.trafo.loc[idx,'lv_bus'])
    H = nx.Graph(G); H.remove_edge(u,v)  # removes all parallel edges between u,v? careful
    # need to remove only this branch; use multigraph instead
    cases.append(bid)

MG = nx.MultiGraph()
MG.add_nodes_from(net0.bus.index)
for _,r in limits.iterrows():
    MG.add_edge(int(r.from_bus), int(r.to_bus), key=r.branch_id)

lo, hi = 0.0, np.inf
binding = []
P1 = 100.0
records = []
for outage in cases:
    if outage is not None:
        kind, idx = outage.rsplit('_',1); idx=int(idx)
        if kind=='line':
            u,v = int(net0.line.loc[idx,'from_bus']), int(net0.line.loc[idx,'to_bus'])
        else:
            u,v = int(net0.trafo.loc[idx,'hv_bus']), int(net0.trafo.loc[idx,'lv_bus'])
        H = nx.MultiGraph(MG); H.remove_edge(u,v,key=outage)
        if not nx.is_connected(H):
            skipped.append(outage)
            continue
    f0,ext0,s0 = flows(0.0, outage)
    f1,ext1,s1 = flows(P1, outage)
    # check ext_grid picks up its rule-A share
    assert abs(ext0 - 197.0*s0) < 1e-6, (outage, ext0, 197*s0)
    limcol = 'normal_mw' if outage is None else 'emergency_mw'
    for _,r in limits.iterrows():
        bid = r.branch_id
        if outage is not None and bid==outage:
            continue
        a = f0[bid]; b = (f1[bid]-f0[bid])/P1
        M = r[limcol]
        # -M <= a + b P <= M
        if abs(b) < 1e-12:
            if abs(a) > M + 1e-9:
                raise RuntimeError(f'infeasible constant {bid} {outage} {a} {M}')
            continue
        p1 = (M-a)/b; p2 = (-M-a)/b
        lcl, hcl = min(p1,p2), max(p1,p2)
        if hcl < hi:
            hi = hcl; binding = [(bid, outage, 'upper' if b>0 else 'lower')]
        elif abs(hcl-hi)<1e-9:
            binding.append((bid,outage,'upper' if b>0 else 'lower'))
        lo = max(lo, lcl)
        records.append((bid,outage,a,b,M,lcl,hcl))

print('skipped (islanding):', skipped)
print('feasible interval:', lo, hi)
print('binding:', binding)

# verify at hi
ans = hi
worst = 0.0
for outage in cases:
    if outage in skipped: continue
    f,ext,s = flows(ans, outage)
    limcol = 'normal_mw' if outage is None else 'emergency_mw'
    for _,r in limits.iterrows():
        bid=r.branch_id
        if bid==outage: continue
        ratio = abs(f[bid])/r[limcol]
        worst = max(worst, ratio)
print('worst utilization at ans:', worst)
print('ANSWER', ans)
json.dump({'value': round(ans,2)}, open('answer.json','w'))
pd.DataFrame(records, columns=['branch','outage','a','b','M','lo','hi']).to_csv('constraint_records.csv', index=False)
'''
open('solve.py','w').write(code)
exec(code)