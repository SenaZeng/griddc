import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp
import networkx as nx, json, time

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
net0 = pp.from_json('network.json')
Pload_total = net0.load.p_mw.sum()
load_by_bus = net0.load.groupby('bus')['p_mw'].sum().to_dict()
print('Pload_total', Pload_total, 'Pmax_total', Pmax_total, 'reserve', Pmax_total-Pload_total)

branch_ids = list(limits.branch_id)
# map branch id to type and index
def branch_type_idx(bid):
    typ, idx = bid.split('_')
    return typ, int(idx)

# Graph of base network all branches in service
Gbase = nx.Graph()
Gbase.add_nodes_from(net0.bus.index)
for _, r in net0.line.iterrows():
    if r.in_service: Gbase.add_edge(int(r.from_bus), int(r.to_bus))
for _, r in net0.trafo.iterrows():
    if r.in_service: Gbase.add_edge(int(r.hv_bus), int(r.lv_bus))
print('base connected', nx.is_connected(Gbase))

# Precompute which outages disconnect
disconnecting = set()
for bid in branch_ids:
    typ, idx = branch_type_idx(bid)
    G = Gbase.copy()
    if typ=='line':
        r=net0.line.loc[idx]
        u=int(r.from_bus); v=int(r.to_bus)
    else:
        r=net0.trafo.loc[idx]
        u=int(r.hv_bus); v=int(r.lv_bus)
    if G.has_edge(u,v): G.remove_edge(u,v)
    if not nx.is_connected(G):
        disconnecting.add(bid)
print('disconnecting outages', sorted(disconnecting), len(disconnecting))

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

def check_feasible(Pdc, verbose=False):
    net = build_net(Pdc)
    max_ratio = 0
    worst = None
    try:
        lf, tf = get_flows(net)
    except Exception as e:
        if verbose: print('base run error', e)
        return False, 999, ('base', str(e))
    # normal limits
    for i, f in enumerate(lf):
        lim = limits.loc[limits.branch_id==f'line_{i}','normal_mw'].values[0]
        ratio = abs(f)/lim if lim>0 else 0
        if ratio > max_ratio:
            max_ratio = ratio; worst = ('normal', f'line_{i}', None, float(f), lim)
    for i, f in enumerate(tf):
        lim = limits.loc[limits.branch_id==f'trafo_{i}','normal_mw'].values[0]
        ratio = abs(f)/lim if lim>0 else 0
        if ratio > max_ratio:
            max_ratio = ratio; worst = ('normal', f'trafo_{i}', None, float(f), lim)
    if max_ratio > 1+1e-9:
        if verbose: print('base violation', worst)
        return False, max_ratio, worst
    # N-1
    for bid in branch_ids:
        typ, idx = branch_type_idx(bid)
        if bid in disconnecting:
            continue
        # toggle out
        if typ=='line':
            net.line.loc[idx, 'in_service'] = False
        else:
            net.trafo.loc[idx, 'in_service'] = False
        try:
            lf, tf = get_flows(net)
        except Exception as e:
            if verbose: print('outage run error', bid, e)
            # restore
            if typ=='line': net.line.loc[idx,'in_service']=True
            else: net.trafo.loc[idx,'in_service']=True
            return False, 999, ('outage', bid, 'runerror')
        # restore
        if typ=='line': net.line.loc[idx,'in_service']=True
        else: net.trafo.loc[idx,'in_service']=True
        # check all except outage branch
        # line flows include all lines; but we must ignore the outaged branch. However res_line for outaged likely NaN or zero.
        for k, f in enumerate(lf):
            bidk = f'line_{k}'
            if bidk == bid: continue
            lim = limits.loc[limits.branch_id==bidk,'emergency_mw'].values[0]
            ratio = abs(f)/lim if lim>0 else 0
            if ratio > max_ratio:
                max_ratio = ratio; worst = ('n-1', bidk, bid, float(f), lim)
        for k, f in enumerate(tf):
            bidk = f'trafo_{k}'
            if bidk == bid: continue
            lim = limits.loc[limits.branch_id==bidk,'emergency_mw'].values[0]
            ratio = abs(f)/lim if lim>0 else 0
            if ratio > max_ratio:
                max_ratio = ratio; worst = ('n-1', bidk, bid, float(f), lim)
    return max_ratio <= 1+1e-9, max_ratio, worst

# coarse scan
for Pdc in [0, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500, 550, 600, 650]:
    t0=time.time()
    feas, maxr, worst = check_feasible(Pdc)
    print(f'Pdc={Pdc:6.1f} feas={feas} max_ratio={maxr:.6f} worst={worst} time={time.time()-t0:.2f}')
