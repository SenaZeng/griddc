import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
P = 157.3
T = len(lp)
hvals = lp['h'].values

# background loads: existing net.load (all scaling=1?)
print('load scaling unique:', net.load.scaling.unique(), 'in_service:', net.load.in_service.unique())
Ltot = net.load.p_mw.sum()
print('Ltot', Ltot)
SumPmax = gens.p_max_mw.sum()
print('SumPmax', SumPmax)

# map generator ids to tables
def set_dispatch(net, S):
    for _, g in gens.iterrows():
        gid = g.gen_id
        p = g.p_max_mw * S / SumPmax
        if gid.startswith('gen_'):
            idx = int(gid.split('_')[1]); net.gen.at[idx,'p_mw'] = p
        elif gid.startswith('sgen_'):
            idx = int(gid.split('_')[1]); net.sgen.at[idx,'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            pass  # slack, absorbs its share automatically since balance holds
        else:
            raise ValueError(gid)

# check all gen/sgen/ext_grid covered by csv
n_units = len(net.gen)+len(net.sgen)+len(net.ext_grid)
print('units in net:', n_units, 'in csv:', len(gens))
print('sgen in_service:', net.sgen.in_service.unique(), 'gen:', net.gen.in_service.unique())

# add DC load
dc_idx = pp.create_load(net, bus=7, p_mw=0.0, q_mvar=0.0)

# branch list matching limits.csv order
branches = []
for _, r in limits.iterrows():
    typ, idx = r.branch_id.split('_'); idx=int(idx)
    branches.append((typ, idx, r.normal_mw, r.emergency_mw))
assert len(branches)==len(net.line)+len(net.trafo)

def run_flows(net, h, x):
    net.load.scaling = h
    net.load.at[dc_idx,'p_mw'] = x
    S = h*Ltot + x
    set_dispatch(net, S)
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_mw.values, net.res_trafo.p_mw_hv.values])
    return f

def connected(net):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for _, l in net.line[net.line.in_service].iterrows():
        G.add_edge(l.from_bus, l.to_bus)
    for _, t in net.trafo[net.trafo.in_service].iterrows():
        G.add_edge(t.hv_bus, t.lv_bus)
    return nx.is_connected(G)

assert connected(net)
scenarios = [('base', None, None)]
for typ, idx, nm, em in branches:
    scenarios.append(('N-1', typ, idx))

A = []; B = []; meta = []
for name, typ, idx in scenarios:
    if typ is not None:
        tab = net.line if typ=='line' else net.trafo
        tab.at[idx,'in_service'] = False
    ok = connected(net)
    if ok:
        a = run_flows(net, 1.0, 0.0)
        b = run_flows(net, 0.0, 1.0)
        # linearity check
        fchk = run_flows(net, 0.8, 100.0)
        err = np.max(np.abs(fchk - (0.8*a + 100.0*b)))
        assert err < 1e-6, err
        A.append(a); B.append(b)
        meta.append((name, typ, idx))
    if typ is not None:
        tab.at[idx,'in_service'] = True
    print(name, typ, idx, 'connected' if ok else 'SKIPPED (islanding)')

A = np.array(A); B = np.array(B)
np.savez('coef.npz', A=A, B=B)
json.dump(meta, open('meta.json','w'))
print('scenarios kept:', len(meta), 'branches:', A.shape[1])