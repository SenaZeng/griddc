import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp
import networkx as nx, time, json, sys

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
net0 = pp.from_json('network.json')
Pload_total = net0.load.p_mw.sum()
load_by_bus = net0.load.groupby('bus')['p_mw'].sum().to_dict()
reserve = Pmax_total - Pload_total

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

# Pre-build empty net structure? Not necessary but maybe optimize later.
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
    lf = net.res_line.p_from_mw.values.copy()
    tf = net.res_trafo.p_hv_mw.values.copy()
    return lf, tf

def check_feasible(Pdc):
    net = build_net(Pdc)
    try:
        lf, tf = get_flows(net)
    except Exception as e:
        return False
    for i, f in enumerate(lf):
        lim = limits.loc[limits.branch_id==f'line_{i}','normal_mw'].values[0]
        if abs(f) > lim + 1e-7:
            return False
    for i, f in enumerate(tf):
        lim = limits.loc[limits.branch_id==f'trafo_{i}','normal_mw'].values[0]
        if abs(f) > lim + 1e-7:
            return False
    for bid in branch_ids:
        typ, idx = branch_type_idx(bid)
        if bid in disconnecting: continue
        if typ=='line': net.line.loc[idx, 'in_service'] = False
        else: net.trafo.loc[idx, 'in_service'] = False
        try:
            lf, tf = get_flows(net)
        except Exception as e:
            if typ=='line': net.line.loc[idx,'in_service']=True
            else: net.trafo.loc[idx,'in_service']=True
            return False
        if typ=='line': net.line.loc[idx,'in_service']=True
        else: net.trafo.loc[idx,'in_service']=True
        for k, f in enumerate(lf):
            bidk = f'line_{k}'
            if bidk == bid: continue
            lim = limits.loc[limits.branch_id==bidk,'emergency_mw'].values[0]
            if abs(f) > lim + 1e-7:
                return False
        for k, f in enumerate(tf):
            bidk = f'trafo_{k}'
            if bidk == bid: continue
            lim = limits.loc[limits.branch_id==bidk,'emergency_mw'].values[0]
            if abs(f) > lim + 1e-7:
                return False
    return True

lo, hi = 0.0, reserve
# ensure hi infeasible? check
print('check hi', check_feasible(hi))
start=time.time()
for it in range(60):
    mid = (lo+hi)/2
    if check_feasible(mid):
        lo = mid
    else:
        hi = mid
    if (hi-lo) < 1e-7:
        print('converged iter', it, 'lo', lo, 'hi', hi)
        break
print('binary done', lo, hi, 'time', time.time()-start)
print('Pmax ~', lo)
# Save lo maybe
json.dump({'lo': lo, 'hi': hi, 'reserve': reserve}, open('binary_result.json','w'))
