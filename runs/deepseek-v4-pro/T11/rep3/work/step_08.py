import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, json, time

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Ptot = gen_df.p_max_mw.sum()
base_load = net.load[['bus','p_mw']].copy()
total_bg = base_load.p_mw.sum()
print('Ptot', Ptot, 'total_bg', total_bg)

# branch id mapping
branch_ids = list(limits.branch_id)
branch_limit_normal = dict(zip(limits.branch_id, limits.normal_mw))
branch_limit_emerg = dict(zip(limits.branch_id, limits.emergency_mw))
# type and index
def branch_key(bid):
    if bid.startswith('line_'):
        return ('line', int(bid.split('_')[1]))
    elif bid.startswith('trafo_'):
        return ('trafo', int(bid.split('_')[1]))
    else:
        raise ValueError(bid)

# prepare case
def prep(net, h=1.0, q=0.0, outage=None):
    n = copy.deepcopy(net)
    total = total_bg*h + q
    n.load.p_mw = base_load.p_mw.values * h
    # set generator outputs (except ext_grid slack)
    for gidx in n.gen.index:
        pmax = n.gen.at[gidx,'max_p_mw']
        n.gen.at[gidx,'p_mw'] = total * pmax / Ptot
    for sidx in n.sgen.index:
        pmax = n.sgen.at[sidx,'max_p_mw']
        n.sgen.at[sidx,'p_mw'] = total * pmax / Ptot
    for eidx in n.ext_grid.index:
        n.ext_grid.at[eidx,'p_mw'] = total * n.ext_grid.at[eidx,'max_p_mw'] / Ptot
    if outage is not None:
        typ, idx = outage
        if typ == 'line':
            n.line.at[idx, 'in_service'] = False
        else:
            n.trafo.at[idx, 'in_service'] = False
    if q != 0:
        pp.create_load(n, 6, p_mw=q, q_mvar=0, name='datacenter')
    return n, total

def get_flows(n):
    pp.rundcpp(n, check_connectivity=False, init='flat')
    flows = {}
    for bid in branch_ids:
        typ, idx = branch_key(bid)
        if typ=='line':
            # If line out, result may be 0 but we skip by branch service
            flows[bid] = n.res_line.at[idx,'p_from_mw']
        else:
            flows[bid] = n.res_trafo.at[idx,'p_hv_mw']
    return flows

# connectedness to determine skipping outages
G = nx.MultiGraph()
G.add_nodes_from(range(net.bus.shape[0]))
for idx,row in net.line.iterrows():
    if row.in_service:
        G.add_edge(int(row.from_bus), int(row.to_bus), key=('line',idx))
for idx,row in net.trafo.iterrows():
    if row.in_service:
        G.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',idx))
disconnecting=[]
for u,v,k in G.edges(keys=True):
    H=G.copy(); H.remove_edge(u,v,key=k)
    if not nx.is_connected(H):
        disconnecting.append(k)
print('disconnecting', disconnecting)

# states: base + outages that keep connected
states = {}
states['base'] = {'outage': None}
for bid in branch_ids:
    key = branch_key(bid)
    if key not in disconnecting:
        states[bid] = {'outage': key}
print('num states', len(states))

# compute A (flow at h=1 q=0) and B (flow at h=1 q=1 minus A)
t0=time.time()
A = {}
B = {}
for name, st in states.items():
    outage = st['outage']
    n0,total0 = prep(net, 1.0, 0.0, outage)
    f0 = get_flows(n0)
    n1,total1 = prep(net, 1.0, 1.0, outage)
    f1 = get_flows(n1)
    A[name] = f0
    B[name] = {bid: f1[bid]-f0[bid] for bid in branch_ids}
    # verify slack share
    if name=='base':
        print('base q=0 ext', n0.res_ext_grid.p_mw.values, 'q=1 ext', n1.res_ext_grid.p_mw.values, 'expected share', total1*197/Ptot)
    if name in ['base','line_0']:
        print(name, 'sample A/B line_0', f0.get('line_0'), B[name].get('line_0'))
print('computed in', time.time()-t0)

# Save A,B as dataframes/json
A_df = pd.DataFrame(A).T
B_df = pd.DataFrame(B).T
A_df.to_csv('coeff_A.csv')
B_df.to_csv('coeff_B.csv')
print(A_df.shape, B_df.shape)
print(A_df.head())
print(B_df.head())

# Quick q bounds for each hour
load_profile = pd.read_csv('load_profile.csv')
hvals = load_profile.h.values
Qmin = np.full(len(hvals), -np.inf)
Qmax = np.full(len(hvals), np.inf)
# Also q must be >=0 later; here branch only
for t,h in enumerate(hvals):
    lo = -1e9; hi=1e9
    for name, st in states.items():
        # limit for branches in this state
        for bid in branch_ids:
            # if outage is same branch, skip
            if st['outage'] is not None and st['outage']==branch_key(bid):
                continue
            a = A[name][bid]
            b = B[name][bid]
            lim = branch_limit_normal[bid] if name=='base' else branch_limit_emerg[bid]
            # constraints: a*h+b*q <= lim ; a*h+b*q >= -lim
            if abs(b)>1e-12:
                lo = max(lo, (-lim - a*h)/b if b>0 else (lim - a*h)/b)  # wait need derive carefully later
                # Let's just derive below
    Qmin[t]=lo; Qmax[t]=hi
print('quick done (may be wrong)')

# derive properly for one hour
t=0; h=hvals[0]
lbs=[]; ubs=[]
for name, st in states.items():
    for bid in branch_ids:
        if st['outage'] is not None and st['outage']==branch_key(bid):
            continue
        a=A[name][bid]; b=B[name][bid]
        lim = branch_limit_normal[bid] if name=='base' else branch_limit_emerg[bid]
        # a*h+b*q <= lim -> b*q <= lim - a*h
        # -lim <= a*h+b*q -> b*q >= -lim - a*h
        if b>1e-12:
            ubs.append((lim - a*h)/b)
            lbs.append((-lim - a*h)/b)
        elif b<-1e-12:
            # b*q <= lim-a*h => q >= (lim-a*h)/b (since divide negative)
            lbs.append((lim - a*h)/b)
            # b*q >= -lim-a*h => q <= (-lim-a*h)/b
            ubs.append((-lim - a*h)/b)
        else:
            if not (-lim <= a*h <= lim):
                print('infeasible independent', name, bid, a*h, lim)
if lbs and ubs:
    lb=max(lbs); ub=min(ubs)
    print('hour1 h', h, 'branch q bounds [',lb,',',ub,']')
