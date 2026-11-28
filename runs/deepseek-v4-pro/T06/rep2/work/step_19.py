import json, os

# Write clean solve script documenting the approach and final answer
script = r'''import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json, warnings
warnings.filterwarnings('ignore')

# Load data
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
h = float(load_profile.loc[load_profile.hour == 1, 'h'].iloc[0])
Pmax_sum = gens.p_max_mw.sum()

# Modify line_17 limits as required
limits.loc[limits.branch_id == 'line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id == 'line_17', 'emergency_mw'] = 552.145

line_ids = [f'line_{i}' for i in range(33)]
trafo_ids = [f'trafo_{i}' for i in range(5)]

def prepare_net(x):
    net = pp.from_json('network.json')
    net.load.p_mw *= h
    net.load.q_mvar *= h
    total_load = net.load.p_mw.sum() + x
    factor = total_load / Pmax_sum
    # generators listed in generators.csv: first 10 are net.gen, next 22 are net.sgen
    for i in range(10):
        net.gen.at[i, 'p_mw'] = gens.loc[i, 'p_max_mw'] * factor
    for i in range(22):
        net.sgen.at[i, 'p_mw'] = gens.loc[10 + i, 'p_max_mw'] * factor
        net.sgen.at[i, 'q_mvar'] = 0.0
    # ext_grid_0 is listed as a generating unit: represent its fixed output with a gen
    # at the same bus; the actual ext_grid remains the slack bus and injects ~0.
    pp.create_gen(net, bus=int(gens.loc[32, 'bus']),
                  p_mw=gens.loc[32, 'p_max_mw'] * factor,
                  min_p_mw=0.0, max_p_mw=float(gens.loc[32, 'p_max_mw']),
                  vm_pu=net.ext_grid.vm_pu.iloc[0], name='ext_grid_as_gen')
    # data centre load at bus 13
    pp.create_load(net, bus=13, p_mw=x, q_mvar=0.0, name='data_centre')
    return net

def dc_flows(net):
    pp.rundcpp(net, trafo_model='t')
    line_flow = net.res_line.p_from_mw.values.copy()
    trafo_flow = np.maximum(net.res_trafo.p_hv_mw.abs().values,
                            net.res_trafo.p_lv_mw.abs().values)
    return line_flow, trafo_flow

def branch_graph(net):
    G = nx.MultiGraph()
    G.add_nodes_from(range(len(net.bus)))
    for i in range(len(net.line)):
        if net.line.in_service.iloc[i]:
            G.add_edge(int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), key=('line', i))
    for j in range(len(net.trafo)):
        if net.trafo.in_service.iloc[j]:
            G.add_edge(int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), key=('trafo', j))
    return G

def feasible(x, tol=1e-7):
    net = prepare_net(x)
    lf, tf = dc_flows(net)

    # Normal state
    for i, b in enumerate(line_ids):
        lim = limits.loc[limits.branch_id == b, 'normal_mw'].iloc[0]
        if abs(lf[i]) > lim + tol:
            return False, abs(lf[i]) - lim, b, 'normal'
    for j, b in enumerate(trafo_ids):
        lim = limits.loc[limits.branch_id == b, 'normal_mw'].iloc[0]
        if tf[j] > lim + tol:
            return False, tf[j] - lim, b, 'normal'

    G = branch_graph(net)

    # N-1: line outages
    for i in range(len(net.line)):
        b = line_ids[i]
        u = int(net.line.from_bus.iloc[i]); v = int(net.line.to_bus.iloc[i])
        H = G.copy()
        if H.has_edge(u, v, key=('line', i)):
            H.remove_edge(u, v, key=('line', i))
        if not nx.is_connected(H):
            continue  # disconnected outage is not considered
        net.line.at[i, 'in_service'] = False
        pp.rundcpp(net, trafo_model='t')
        lf2 = net.res_line.p_from_mw.values.copy()
        tf2 = np.maximum(net.res_trafo.p_hv_mw.abs().values,
                         net.res_trafo.p_lv_mw.abs().values)
        net.line.at[i, 'in_service'] = True
        for k, bb in enumerate(line_ids):
            if k == i: continue
            lim = limits.loc[limits.branch_id == bb, 'emergency_mw'].iloc[0]
            if abs(lf2[k]) > lim + tol:
                return False, abs(lf2[k]) - lim, bb, f'N-1 out {b}'
        for k, bb in enumerate(trafo_ids):
            lim = limits.loc[limits.branch_id == bb, 'emergency_mw'].iloc[0]
            if tf2[k] > lim + tol:
                return False, tf2[k] - lim, bb, f'N-1 out {b}'

    # N-1: trafo outages
    for j in range(len(net.trafo)):
        b = trafo_ids[j]
        u = int(net.trafo.hv_bus.iloc[j]); v = int(net.trafo.lv_bus.iloc[j])
        H = G.copy()
        if H.has_edge(u, v, key=('trafo', j)):
            H.remove_edge(u, v, key=('trafo', j))
        if not nx.is_connected(H):
            continue
        net.trafo.at[j, 'in_service'] = False
        pp.rundcpp(net, trafo_model='t')
        lf2 = net.res_line.p_from_mw.values.copy()
        tf2 = np.maximum(net.res_trafo.p_hv_mw.abs().values,
                         net.res_trafo.p_lv_mw.abs().values)
        net.trafo.at[j, 'in_service'] = True
        for k, bb in enumerate(line_ids):
            lim = limits.loc[limits.branch_id == bb, 'emergency_mw'].iloc[0]
            if abs(lf2[k]) > lim + tol:
                return False, abs(lf2[k]) - lim, bb, f'N-1 out {b}'
        for k, bb in enumerate(trafo_ids):
            if k == j: continue
            lim = limits.loc[limits.branch_id == bb, 'emergency_mw'].iloc[0]
            if tf2[k] > lim + tol:
                return False, tf2[k] - lim, bb, f'N-1 out {b}'

    return True, 0, '', ''

# Binary search for the maximum feasible data-centre load.
lo, hi = 0.0, 300.0
assert not feasible(hi)[0]
for _ in range(60):
    mid = (lo + hi) / 2.0
    if feasible(mid)[0]:
        lo = mid
    else:
        hi = mid
    if hi - lo < 1e-10:
        break

# Refine using the exact linear sensitivity of the binding constraint (line_9 normal).
def line9_flow(x):
    net = prepare_net(x)
    lf, _ = dc_flows(net)
    return lf[9]

x0, x1 = 0.0, 300.0
f0, f1 = line9_flow(x0), line9_flow(x1)
limit_line9 = limits.loc[limits.branch_id == 'line_9', 'normal_mw'].iloc[0]
x_opt = x0 + (limit_line9 - f0) * (x1 - x0) / (f1 - f0)

answer = {'value': float(x_opt)}
with open('answer.json', 'w') as f:
    json.dump(answer, f, indent=2)
print('Optimal data centre load:', x_opt)
print('feasible at optimum:', feasible(x_opt)[0])
print('answer.json written')
'''
open('solve.py','w').write(script)
# Execute to generate answer.json
exec(open('solve.py').read())
print('answer.json content:', open('answer.json').read())
