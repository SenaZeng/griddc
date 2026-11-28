import pandapower as pp, numpy as np, pandas as pd, networkx as nx
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
loads0 = net.load[['bus','p_mw']].copy()
Ltot=loads0.p_mw.sum(); pmax=gens.p_max_mw.values; Pt=pmax.sum(); nbus=len(net.bus)
br = lim.branch_id.tolist()
def branch_buses(bid):
    idx=int(bid.split('_')[1])
    if bid.startswith('line'): r=net.line.loc[idx]; return int(r.from_bus), int(r.to_bus)
    r=net.trafo.loc[idx]; return int(r.hv_bus), int(r.lv_bus)
edges = {b:branch_buses(b) for b in br}

def build_net(Pdc, outage=None):
    n = pp.from_json('network.json')
    n.gen = n.gen.iloc[0:0]; n.sgen = n.sgen.iloc[0:0]
    p = pmax*(Ltot+Pdc)/Pt
    agg = {}
    for g,b in zip(p, gens.bus): agg[int(b)] = agg.get(int(b),0.0)+float(g)
    for b,v in agg.items(): pp.create_sgen(n, b, p_mw=v)
    n.load.loc[n.load.bus==2, 'p_mw'] += Pdc
    if outage is not None:
        kind,idx = outage.split('_'); idx=int(idx)
        if kind=='line': n.line.loc[idx,'in_service']=False
        else: n.trafo.loc[idx,'in_service']=False
    return n

def connected(outage):
    if outage is None: return True
    G=nx.Graph()
    G.add_nodes_from(range(nbus))
    for b,(f,t) in edges.items():
        if b!=outage: G.add_edge(f,t)
    return nx.is_connected(G)

def flows(Pdc, outage=None):
    n = build_net(Pdc, outage)
    pp.rundcpp(n)
    out={}
    for i,row in lim.iterrows():
        bid=row.branch_id
        if bid==outage: continue
        idx=int(bid.split('_')[1])
        if bid.startswith('line'): out[bid]=float(n.res_line.p_from_mw.iloc[idx])
        else: out[bid]=float(n.res_trafo.p_hv_mw.iloc[idx])
    return out, n

# connectivity of outages
valid = [b for b in br if connected(b)]
print('valid outages', len(valid), 'of', len(br), [b for b in br if b not in valid])
f0,n0 = flows(0.0)
print('sum res bus', n0.res_bus.p_mw.sum(), 'ext grid', n0.res_ext_grid.p_mw.values)
print('max loading normal at Pdc=0')
lim_map = {r.branch_id:(r.normal_mw, r.emergency_mw) for r in lim.itertuples()}
for b in br: print(b, round(f0[b],3), lim_map[b][0], round(abs(f0[b])/lim_map[b][0]*100,2))