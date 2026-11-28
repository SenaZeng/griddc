import json, os
value = 257.41025
with open('answer.json','w',encoding='utf-8') as f:
    json.dump({'value': value}, f)
print(open('answer.json',encoding='utf-8').read())

solve_code = r'''
"""T06: maximize data-center load at bus 13 under Rule A, DC flow, normal + N-1 security."""
import json
import numpy as np
import pandas as pd
import networkx as nx
import pandapower as pp

DC_BUS = 13

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
S = float(gens.p_max_mw.sum())  # includes gen, sgen and ext_grid

lim = {}
for _, r in limits.iterrows():
    typ, idx = r.branch_id.split('_')
    lim[(typ, int(idx))] = (float(r.normal_mw), float(r.emergency_mw))
lim[('line', 17)] = (460.121, 552.145)

base = pp.from_json('network.json')
branches = [('line', i) for i in range(len(base.line))] + \
           [('trafo', i) for i in range(len(base.trafo))]

def setup_net(x):
    net = pp.from_json('network.json')
    total_load = float(net.load.p_mw.sum()) + x
    scale = total_load / S
    # ext_grid_0 is the reference machine. Since total non-slack generation is
    # (S - 197) * total_load / S, the slack machine automatically takes exactly
    # 197 * total_load / S, as required by Rule A.
    for _, row in gens.iterrows():
        if row.gen_id.startswith('gen_'):
            net.gen.at[int(row.gen_id.split('_')[1]), 'p_mw'] = row.p_max_mw * scale
        elif row.gen_id.startswith('sgen_'):
            net.sgen.at[int(row.gen_id.split('_')[1]), 'p_mw'] = row.p_max_mw * scale
    mask = net.load.bus == DC_BUS
    net.load.loc[mask, 'p_mw'] = net.load.loc[mask, 'p_mw'].values[0] + x
    return net

def flows_for(x, outage=None):
    net = setup_net(x)
    if outage is not None:
        typ, idx = outage
        (net.line if typ == 'line' else net.trafo).at[idx, 'in_service'] = False
    pp.rundcpp(net)
    f = {}
    for i in range(len(net.line)):
        f[('line', i)] = float(net.res_line.at[i, 'p_from_mw']) if net.line.at[i, 'in_service'] else np.nan
    for i in range(len(net.trafo)):
        f[('trafo', i)] = float(net.res_trafo.at[i, 'p_hv_mw']) if net.trafo.at[i, 'in_service'] else np.nan
    return f

def connected_without(outage):
    net = pp.from_json('network.json')
    typ, idx = outage
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i, r in net.line.iterrows():
        if typ == 'line' and i == idx:
            continue
        G.add_edge(int(r.from_bus), int(r.to_bus))
    for i, r in net.trafo.iterrows():
        if typ == 'trafo' and i == idx:
            continue
        G.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(G)

scenarios = [('normal', None, 0)]
for b in branches:
    if connected_without(b):
        scenarios.append((f'out_{b[0]}_{b[1]}', b, 1))

xmax = float('inf')
for name, outage, kind in scenarios:
    f0 = flows_for(0.0, outage)
    f1 = flows_for(1.0, outage)
    for b in branches:
        if outage is not None and b == outage:
            continue
        a = f0[b]
        slope = f1[b] - a
        limit = lim[b][kind]
        if abs(slope) < 1e-12:
            assert abs(a) <= limit + 1e-7
        else:
            upper = max((limit - a) / slope, (-limit - a) / slope)
            xmax = min(xmax, upper)

with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': xmax}, f)
print(xmax)
'''
with open('solve.py','w',encoding='utf-8') as f:
    f.write(solve_code)
print('solve.py written')
