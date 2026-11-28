code = r'''
"""T03: max datacenter power at bus 1 with preventive N-1 DC security."""
import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx, json

NET = 'network.json'
net = pp.from_json(NET)
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv').set_index('branch_id')
P_TOT = gens.p_max_mw.sum()
L = net.load.p_mw.sum()          # h = 1
DC_BUS = 1
bids = ['line_%d' % i for i in range(len(net.line))] + ['trafo_%d' % i for i in range(len(net.trafo))]
assert list(lim.index) == bids

def set_dispatch(n, S):
    """Rule A: p_i = p_max_i * S / sum(p_max)"""
    for e in ['gen', 'sgen', 'ext_grid']:
        n[e].p_mw = 0.0
    for _, r in gens.iterrows():
        parts = r.gen_id.split('_'); i = int(parts[-1]); kind = '_'.join(parts[:-1])
        n[kind].at[i, 'p_mw'] = r.p_max_mw / P_TOT * S

def flows(skip, D):
    n = copy.deepcopy(net)
    if skip is not None:
        k, i = skip.split('_'); n[k].at[int(i), 'in_service'] = False
    set_dispatch(n, L + D)                 # total generation = background load + DC
    pp.create_load(n, DC_BUS, p_mw=D)      # datacenter load
    pp.rundcpp(n)
    return dict(zip(bids, np.concatenate([n.res_line.p_from_mw.values,
                                          n.res_trafo.p_hv_mw.values])))

def connected(skip):
    G = nx.Graph(); G.add_nodes_from(net.bus.index)
    for i, r in net.line.iterrows():
        if 'line_%d' % i != skip: G.add_edge(r.from_bus, r.to_bus)
    for i, r in net.trafo.iterrows():
        if 'trafo_%d' % i != skip: G.add_edge(r.hv_bus, r.lv_bus)
    return nx.number_connected_components(G) == 1

# DC power flow is linear in D -> superposition: f(D) = f0 + D*(f1-f0)
cases = [None] + [b for b in bids if connected(b)]
coeff = {}
for skip in cases:
    f0 = flows(skip, 0.0); f1 = flows(skip, 1.0)
    coeff[skip] = [(b, f0[b], f1[b] - f0[b]) for b in bids if b != skip]

Dmax, arg = np.inf, None
for skip, rows in coeff.items():
    col = 'normal_mw' if skip is None else 'emergency_mw'
    for b, a, d in rows:
        Lm = lim.loc[b, col]
        c = np.inf if abs(d) < 1e-12 else max((-Lm - a) / d, (Lm - a) / d)
        if c < Dmax: Dmax, arg = c, (skip, b, a, d, Lm)
print('binding:', arg)
print('Dmax =', Dmax)
json.dump({'value': round(float(Dmax), 4)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))