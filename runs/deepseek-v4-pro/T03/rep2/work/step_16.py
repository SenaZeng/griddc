import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json

# Read data
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
net0 = pp.from_json('network.json')

D = float(net0.load.p_mw.sum())
C = float(gen_df.p_max_mw.sum())
bus_data_center = 1
base_load = net0.load.set_index('bus')['p_mw'].reindex(net0.bus.index, fill_value=0.0)

def parse_id(branch_id):
    comp, _, idx = branch_id.partition('_')
    if comp == 'ext':
        comp = 'ext_grid'
        idx = idx.partition('_')[2] if '_' in idx else idx
    return comp, int(idx)

def set_generators(n, P):
    alpha = (D + P) / C
    for _, row in gen_df.iterrows():
        gid = row.gen_id
        p = row.p_max_mw * alpha
        if gid.startswith('gen_'):
            n.gen.at[int(gid[4:]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            n.sgen.at[int(gid[5:]), 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            idx = int(gid[len('ext_grid_'):])
            n.ext_grid.at[idx, 'max_p_mw'] = row.p_max_mw
            n.ext_grid.at[idx, 'min_p_mw'] = 0.0

def make_net(P, outage=None):
    n = pp.from_json('network.json')
    # h = 1
    for b in n.load.bus.unique():
        n.load.loc[n.load.bus == b, 'p_mw'] = base_load[b]
    # data center
    n.load.loc[n.load.bus == bus_data_center, 'p_mw'] += P
    set_generators(n, P)
    if outage is not None:
        if outage.startswith('line_'):
            n.line.at[int(outage[5:]), 'in_service'] = False
        elif outage.startswith('trafo_'):
            n.trafo.at[int(outage[6:]), 'in_service'] = False
    pp.rundcpp(n, init='flat')
    if not n.converged:
        raise RuntimeError(f'PF did not converge for {outage}, P={P}')
    return n

def flows(n):
    return (n.res_line['p_from_mw'].to_numpy(dtype=float),
            n.res_trafo['p_hv_mw'].to_numpy(dtype=float))

def limit_arrays():
    line_n = np.full(len(net0.line), np.nan)
    line_e = np.full(len(net0.line), np.nan)
    trafo_n = np.full(len(net0.trafo), np.nan)
    trafo_e = np.full(len(net0.trafo), np.nan)
    for _, row in limits_df.iterrows():
        bid = row.branch_id
        idx = int(bid.split('_', 1)[1])
        if bid.startswith('line_'):
            line_n[idx] = row.normal_mw
            line_e[idx] = row.emergency_mw
        else:
            trafo_n[idx] = row.normal_mw
            trafo_e[idx] = row.emergency_mw
    return line_n, line_e, trafo_n, trafo_e

line_n, line_e, trafo_n, trafo_e = limit_arrays()

def upper_bound(f0, s, lim):
    ub = np.inf
    for f, sens, L in zip(f0, s, lim):
        if np.isnan(L) or np.isnan(f) or np.isnan(sens):
            continue
        if abs(sens) < 1e-12:
            if abs(f) > L + 1e-7:
                return -np.inf
        elif sens > 0:
            ub = min(ub, (L - f) / sens)
        else:
            ub = min(ub, (-L - f) / sens)
    return ub

# Normal state
n0 = make_net(0.0)
f0l, f0t = flows(n0)
n1 = make_net(1.0)
f1l, f1t = flows(n1)
ub = upper_bound(np.r_[f0l, f0t], np.r_[f1l - f0l, f1t - f0t], np.r_[line_n, trafo_n])

# Connectivity / outages
G = nx.MultiGraph()
G.add_nodes_from(net0.bus.index)
for idx, row in net0.line.iterrows():
    if row.in_service:
        G.add_edge(row.from_bus, row.to_bus, key=('line', idx))
for idx, row in net0.trafo.iterrows():
    if row.in_service:
        G.add_edge(row.hv_bus, row.lv_bus, key=('trafo', idx))

skip = []
for _, row in limits_df.iterrows():
    bid = row.branch_id
    if bid.startswith('line_'):
        idx = int(bid[5:]); u = net0.line.at[idx, 'from_bus']; v = net0.line.at[idx, 'to_bus']; key = ('line', idx)
    else:
        idx = int(bid[6:]); u = net0.trafo.at[idx, 'hv_bus']; v = net0.trafo.at[idx, 'lv_bus']; key = ('trafo', idx)
    H = G.copy()
    for k in list(H.edges(keys=True)):
        if k[2] == key:
            H.remove_edge(k[0], k[1], key=k[2])
            break
    if not nx.is_connected(H):
        skip.append(bid)

# N-1
for _, row in limits_df.iterrows():
    bid = row.branch_id
    if bid in skip:
        continue
    n0c = make_net(0.0, bid)
    f0l, f0t = flows(n0c)
    n1c = make_net(1.0, bid)
    f1l, f1t = flows(n1c)
    sl = f1l - f0l
    st = f1t - f0t
    le = line_e.copy(); te = trafo_e.copy()
    if bid.startswith('line_'):
        le[int(bid[5:])] = np.nan
    else:
        te[int(bid[6:])] = np.nan
    ub = min(ub, upper_bound(np.r_[f0l, f0t], np.r_[sl, st], np.r_[le, te]))

# Generation capacity
ub = min(ub, C - D)

print('max P:', ub)
print('binding capacity slack', C - D)
print('skipped outages:', skip)

# verification at optimal
n_opt = make_net(ub)
print('normal converged:', n_opt.converged)
n_opt_out = make_net(ub, 'line_8')
f0l, f0t = flows(n_opt_out)
print('line_0 flow after line_8 outage at optimum:', f0l[0], 'limit:', line_e[0])

with open('answer.json', 'w') as f:
    json.dump({'value': float(ub)}, f)
print('answer.json written')
