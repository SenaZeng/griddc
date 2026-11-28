import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp
import networkx as nx, json

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
net0 = pp.from_json('network.json')
Pload_total = net0.load.p_mw.sum()
load_by_bus = net0.load.groupby('bus')['p_mw'].sum().to_dict()

branch_ids = list(limits.branch_id)
def branch_type_idx(bid):
    typ, idx = bid.split('_')
    return typ, int(idx)
Gbase = nx.Graph(); Gbase.add_nodes_from(net0.bus.index)
for _, r in net0.line.iterrows():
    if r.in_service: Gbase.add_edge(int(r.from_bus), int(r.to_bus))
for _, r in net0.trafo.iterrows():
    if r.in_service: Gbase.add_edge(int(r.hv_bus), int(r.lv_bus))
disconnecting = set()
for bid in branch_ids:
    typ, idx = branch_type_idx(bid)
    G = Gbase.copy()
    if typ=='line': r=net0.line.loc[idx]; u=int(r.from_bus); v=int(r.to_bus)
    else: r=net0.trafo.loc[idx]; u=int(r.hv_bus); v=int(r.lv_bus)
    if G.has_edge(u,v): G.remove_edge(u,v)
    if not nx.is_connected(G): disconnecting.add(bid)

def build_net(Pdc):
    net = pp.from_json('network.json')
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for b, p in load_by_bus.items():
        val = p + (Pdc if b==2 else 0.0)
        if val != 0:
            pp.create_load(net, b, p_mw=val, q_mvar=0, name='load_b{}'.format(b))
    totalP = Pload_total + Pdc
    for _, g in gens.iterrows():
        pg = g.p_max_mw * totalP / Pmax_total
        if pg != 0:
            pp.create_gen(net, int(g.bus), p_mw=pg, vm_pu=1.02, name=str(g.gen_id))
    return net

def get_flows(net):
    rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    return net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()

def evaluate(Pdc):
    net = build_net(Pdc)
    lf, tf = get_flows(net)
    rows = []
    for i,f in enumerate(lf):
        bid=f'line_{i}'
        lim = limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        rows.append(('normal', bid, None, float(f), float(lim), abs(f)/lim))
    for i,f in enumerate(tf):
        bid=f'trafo_{i}'
        lim = limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        rows.append(('normal', bid, None, float(f), float(lim), abs(f)/lim))
    for out in branch_ids:
        if out in disconnecting: continue
        typ, idx = branch_type_idx(out)
        if typ=='line': net.line.loc[idx,'in_service']=False
        else: net.trafo.loc[idx,'in_service']=False
        lf, tf = get_flows(net)
        if typ=='line': net.line.loc[idx,'in_service']=True
        else: net.trafo.loc[idx,'in_service']=True
        for i,f in enumerate(lf):
            bid=f'line_{i}'
            if bid==out: continue
            lim = limits.loc[limits.branch_id==bid,'emergency_mw'].values[0]
            rows.append(('n-1', bid, out, float(f), float(lim), abs(f)/lim))
        for i,f in enumerate(tf):
            bid=f'trafo_{i}'
            if bid==out: continue
            lim = limits.loc[limits.branch_id==bid,'emergency_mw'].values[0]
            rows.append(('n-1', bid, out, float(f), float(lim), abs(f)/lim))
    return rows

lo = 106.80738399518299
hi = 106.80738407356252
# also maybe exact? Use mid
for Pdc in [lo, (lo+hi)/2, hi]:
    rows = evaluate(Pdc)
    rows_sorted = sorted(rows, key=lambda x: -x[5])
    print(f'\n===== Pdc = {Pdc:.12f} =====')
    print('generation adequacy ratio', (Pload_total+Pdc)/Pmax_total)
    for r in rows_sorted[:20]:
        if r[5] >= 0.99:
            print(f'{r[0]:6s} branch={r[1]:10s} outage={str(r[2]):10s} flow={r[3]:12.6f} limit={r[4]:9.3f} ratio={r[5]:.10f}')
