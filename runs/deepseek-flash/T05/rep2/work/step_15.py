import json
solve = r'''
"""T05: max data-center load at bus 2 with preventive N-1 security, rule A dispatch."""
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

g   = pd.read_csv('generators.csv')      # all units: gen_*, sgen_*, ext_grid_* (authoritative)
lim = pd.read_csv('limits.csv')          # authoritative branch limits
fund= pp.from_json('network.json')
nb  = len(fund.bus); DC_BUS = 2
Pload = fund.load.p_mw.sum()             # h = 1
Pmax  = g.p_max_mw.sum()                 # sum of all unit max outputs (rule A denominator)
pmax_bus = np.zeros(nb); load_bus = np.zeros(nb)
for _, r in g.iterrows():     pmax_bus[int(r.bus)] += r.p_max_mw
for _, r in fund.load.iterrows(): load_bus[int(r.bus)] += r.p_mw

# net injections (generation - load - data center) are affine in D; both directions sum to 0
p_a = pmax_bus/Pmax*Pload - load_bus      # D = 0
p_b = pmax_bus/Pmax; p_b[DC_BUS] -= 1.0   # d/dD (unit shares minus data-center draw)

def flows(inj, out=None):
    m = pp.from_json('network.json')
    m.load['p_mw'] = 0.0; m.load['q_mvar'] = 0.0
    m.sgen['p_mw'] = 0.0; m.sgen['q_mvar'] = 0.0
    m.gen['in_service'] = False; m.shunt['in_service'] = False
    if out is not None:                       # contingency: single branch out of service
        if out.startswith('line_'):  m.line.loc[int(out[5:]),  'in_service'] = False
        else:                        m.trafo.loc[int(out[6:]), 'in_service'] = False
    for b in range(nb):
        if abs(inj[b]) > 1e-12:
            pp.create_sgen(m, b, p_mw=float(inj[b]), q_mvar=0.0)
    pp.rundcpp(m)
    f = {f'line_{i}':  m.res_line.loc[i, 'p_from_mw']  for i in m.line.index}
    f.update({f'trafo_{i}': m.res_trafo.loc[i, 'p_hv_mw'] for i in m.trafo.index})
    return f

branches = [f'line_{i}' for i in fund.line.index] + [f'trafo_{i}' for i in fund.trafo.index]
norm = dict(zip(lim.branch_id, lim.normal_mw)); emer = dict(zip(lim.branch_id, lim.emergency_mw))

def connected(out):
    G = nx.Graph(); G.add_nodes_from(range(nb))
    for i in fund.line.index:
        if f'line_{i}' == out: continue
        G.add_edge(int(fund.line.loc[i,'from_bus']), int(fund.line.loc[i,'to_bus']))
    for i in fund.trafo.index:
        if f'trafo_{i}' == out: continue
        G.add_edge(int(fund.trafo.loc[i,'hv_bus']), int(fund.trafo.loc[i,'lv_bus']))
    return nx.is_connected(G)

data = {}; Dmax = float('inf')
for out in [None] + branches:
    if out is not None and not connected(out):
        continue                                  # islanding contingencies are excluded
    f1 = flows(p_a, out); f2 = flows(p_a + p_b, out)
    L  = norm if out is None else emer
    for br in branches:
        if br == out: continue
        a = f1[br]; b = f2[br] - f1[br]; l = L[br]
        data[(br, out)] = (a, b, l)
        if b > 1e-12:    Dmax = min(Dmax, ( l - a)/b)
        elif b < -1e-12: Dmax = min(Dmax, (-l - a)/b)

Dmax = min(Dmax, Pmax - Pload)                    # rule-A / generation adequacy bound
hits = [{'branch': br, 'outage': out}
        for (br, out), (a, b, l) in data.items() if abs(a + b*Dmax) >= 0.999*l - 1e-9]
if (Pload + Dmax) >= 0.999*Pmax:
    hits.append({'branch': 'generation_adequacy', 'outage': None})
print('Dmax =', Dmax, ' (gen headroom', Pmax - Pload, ')  ratio', (Pload+Dmax)/Pmax)
json.dump({'constraints': hits}, open('answer.json','w'), indent=1)
print(json.dumps({'constraints': hits}, indent=1))
'''
open('solve.py','w').write(solve)
exec(compile(solve,'solve.py','exec'))
