import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json, time, sys

t0=time.time()
net0 = pp.from_json('network.json')
D = float(net0.load.p_mw.sum())
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
C = float(gen_df.p_max_mw.sum())
print('D,C,capacity_slack', D, C, C-D)

# Base load vector by bus index from net0.load; but if bus not in load, zero.
base_load = net0.load.set_index('bus')['p_mw'].reindex(net0.bus.index, fill_value=0.0)
bus1 = 1

def set_gens(n, P):
    alpha = (D + P)/C
    for _, row in gen_df.iterrows():
        gid = row.gen_id
        p = row.p_max_mw * alpha
        if gid.startswith('gen_'):
            n.gen.at[int(gid[4:]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            n.sgen.at[int(gid[5:]), 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            n.ext_grid.at[int(gid[9:]), 'max_p_mw'] = row.p_max_mw
            n.ext_grid.at[int(gid[9:]), 'min_p_mw'] = 0.0

def make_net(P, outage=None):
    n = pp.from_json('network.json')
    # set loads
    for b in n.load.bus.unique():
        n.load.loc[n.load.bus == b, 'p_mw'] = base_load[b]
    n.load.loc[n.load.bus == bus1, 'p_mw'] += P
    set_gens(n, P)
    if outage is not None:
        if outage.startswith('line_'):
            n.line.at[int(outage[5:]), 'in_service'] = False
        elif outage.startswith('trafo_'):
            n.trafo.at[int(outage[6:]), 'in_service'] = False
    pp.rundcpp(n, init='flat')
    return n

def branch_flows(n):
    line_f = n.res_line['p_from_mw'].values.astype(float)
    trafo_f = n.res_trafo['p_hv_mw'].values.astype(float)
    return line_f, trafo_f

# Build branch list and graph
G = nx.Graph()
G.add_nodes_from(net0.bus.index)
for idx, row in net0.line.iterrows():
    if row.in_service:
        G.add_edge(row.from_bus, row.to_bus, branch=('line', idx))
for idx, row in net0.trafo.iterrows():
    if row.in_service:
        G.add_edge(row.hv_bus, row.lv_bus, branch=('trafo', idx))
print('base connected', nx.is_connected(G))

branch_ids = limits_df.branch_id.tolist()
skip_outages = []
for bid in branch_ids:
    if bid.startswith('line_'):
        u = net0.line.at[int(bid[5:]),'from_bus']; v = net0.line.at[int(bid[5:]),'to_bus']
    elif bid.startswith('trafo_'):
        u = net0.trafo.at[int(bid[6:]),'hv_bus']; v = net0.trafo.at[int(bid[6:]),'lv_bus']
    H = G.copy()
    if H.has_edge(u,v):
        H.remove_edge(u,v)
    else:
        print('edge not found?', bid)
    if not nx.is_connected(H):
        skip_outages.append(bid)
print('skip outages (disconnected):', skip_outages)

# Helper: max P from base f and sens with limit
def bounds_from_flows(f0, s, limits):
    # returns upper bound and infeasible flags
    ub = np.inf
    for i in range(len(f0)):
        if np.isnan(f0[i]) or np.isnan(s[i]):
            continue
        L = limits[i]
        # if branch out of service in this contingency f0/s nan? limits still length same; handled outside
        if L is None or np.isnan(L):
            continue
        if abs(s[i]) < 1e-9:
            if abs(f0[i]) > L + 1e-6:
                return -np.inf  # infeasible any P
        elif s[i] > 0:
            ub_i = (L - f0[i])/s[i]
        else:
            ub_i = (-L - f0[i])/s[i]
        if ub_i < ub:
            ub = ub_i
    return ub

# normal case
n0 = make_net(0.0, None)
f0_line, f0_trafo = branch_flows(n0)
n1 = make_net(1.0, None)
f1_line, f1_trafo = branch_flows(n1)
s_line = f1_line - f0_line
s_trafo = f1_trafo - f0_trafo
print('normal f0 line', f0_line)
print('normal s line', s_line)
print('normal f0 trafo', f0_trafo)
print('normal s trafo', s_trafo)

# Build normal limits arrays aligned to net.line index 0..32 and net.trafo 0..4
normal_line_lim = np.full(len(net0.line), np.nan)
normal_trafo_lim = np.full(len(net0.trafo), np.nan)
emerg_line_lim = np.full(len(net0.line), np.nan)
emerg_trafo_lim = np.full(len(net0.trafo), np.nan)
for _, row in limits_df.iterrows():
    bid = row.branch_id
    idx = int(bid.split('_',1)[1])
    if bid.startswith('line_'):
        normal_line_lim[idx] = row.normal_mw
        emerg_line_lim[idx] = row.emergency_mw
    elif bid.startswith('trafo_'):
        normal_trafo_lim[idx] = row.normal_mw
        emerg_trafo_lim[idx] = row.emergency_mw

ub_normal = bounds_from_flows(np.concatenate([f0_line, f0_trafo]), np.concatenate([s_line, s_trafo]), np.concatenate([normal_line_lim, normal_trafo_lim]))
print('normal upper bound', ub_normal)

# contingency cases
ub = np.inf
bind_info=[]
# Include normal branch constraints already; now N-1
for bid in branch_ids:
    if bid in skip_outages:
        continue
    # Make net once? use make_net for P=0 and P=1
    try:
        n0c = make_net(0.0, bid)
        f0l, f0t = branch_flows(n0c)
        n1c = make_net(1.0, bid)
        f1l, f1t = branch_flows(n1c)
    except Exception as e:
        print('ERROR contingency', bid, e)
        continue
    sl = f1l - f0l
    st = f1t - f0t
    # limits: emergency for all branches except outaged (should be nan anyway)
    # But normal/emergency arrays have values for outaged branch too; we need mask out outaged branch.
    em_line = emerg_line_lim.copy()
    em_trafo = emerg_trafo_lim.copy()
    if bid.startswith('line_'):
        em_line[int(bid[5:])] = np.nan
        # also set flows/limits for outaged line no constraint; f0 might nan
    elif bid.startswith('trafo_'):
        em_trafo[int(bid[6:])] = np.nan
    f_all = np.concatenate([f0l, f0t])
    s_all = np.concatenate([sl, st])
    lim_all = np.concatenate([em_line, em_trafo])
    ub_c = bounds_from_flows(f_all, s_all, lim_all)
    if ub_c < ub:
        ub = ub_c
        bind_info.append(('new_min', bid, ub_c))
    if ub_c < 0:
        print('infeasible at contingency', bid, 'ub', ub_c)
print('N-1 upper bound', ub)
print('binding updates', bind_info[-10:])

# Generator capacity bound
ub = min(ub, C-D)
print('final max P', ub)
print('time', time.time()-t0)

# Save detailed results perhaps
