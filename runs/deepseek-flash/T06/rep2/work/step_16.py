solver = r'''
"""T06: maximize datacenter load at bus 13 subject to DC-flow normal + N-1 limits.

Model (as required by the task):
  * DC power flow exactly as pandapower.rundcpp (linearised).
  * Generators: every unit listed in generators.csv (gens, sgens and ext_grid_0),
    dispatched by rule A:  p_g = p_max_g * P / sum(p_max),  P = background load + datacenter.
  * Data centre: extra load at bus 13, dc >= 0.
  * Limits: limits.csv (with line_17 replaced by 460.121 / 552.145 MW).
  * N-1: each single branch outage whose removal keeps the graph connected.
Flows are affine in dc -> flow = a + b*dc, so |a + b*dc| <= L gives a box on dc;
the answer is the smallest upper bound.
"""
import json
import warnings
import numpy as np
import pandas as pd
import networkx as nx
import pandapower as pp

warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
net.line['max_i_ka'] = 9999.0            # current limits are not used
gens = pd.read_csv('generators.csv')     # authoritative unit list / p_max
lim = pd.read_csv('limits.csv')          # authoritative branch limits

BG = net.load.p_mw.sum()                 # h = 1
PMax = gens.p_max_mw.values
PTOT = PMax.sum()

NEW = {'line_17': (460.121, 552.145)}
limits = {}
for _, r in lim.iterrows():
    kind, idx = r.branch_id.rsplit('_', 1)
    n, e = (NEW[r.branch_id] if r.branch_id in NEW
            else (r.normal_mw, r.emergency_mw))
    limits[(kind, int(idx))] = (n, e)

branches = [('line', i) for i in net.line.index] + [('trafo', i) for i in net.trafo.index]
bus_of = {('line', i): (net.line.at[i, 'from_bus'], net.line.at[i, 'to_bus']) for i in net.line.index}
bus_of.update({('trafo', i): (net.trafo.at[i, 'hv_bus'], net.trafo.at[i, 'lv_bus']) for i in net.trafo.index})

dc_load = pp.create_load(net, bus=13, p_mw=0.0, q_mvar=0.0, name='datacenter')


def set_state(out=None):
    for t, i in branches:
        net[t].at[i, 'in_service'] = True
    if out is not None:
        net[out[0]].at[out[1], 'in_service'] = False


def connected(out=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for b in branches:
        if out is not None and b == out:
            continue
        G.add_edge(*bus_of[b])
    return nx.is_connected(G)


def flows(P):
    """dispatch by rule A for total load P, return {branch: p_from MW}."""
    for _, r in gens.iterrows():
        kind, idx = r.gen_id.rsplit('_', 1)
        idx = int(idx)
        if kind == 'ext_grid':
            continue                      # slack: balances to p_max*P/PTOT automatically
        net[kind].at[idx, 'p_mw'] = r.p_max_mw * P / PTOT
    net.load.at[dc_load, 'p_mw'] = P - BG
    pp.rundcpp(net)
    out = {}
    for b in branches:
        t, i = b
        if not net[t].at[i, 'in_service']:
            continue
        out[b] = (net.res_line.at[i, 'p_from_mw'] if t == 'line'
                  else net.res_trafo.at[i, 'p_hv_mw'])
    return out


# sanity: the ext_grid pickup must equal rule-A dispatch
set_state()
f = flows(BG + 100.0)
assert abs(net.res_ext_grid.p_mw.values[0] - 197.0 * (BG + 100.0) / PTOT) < 1e-6

upper = np.inf
for out in [None] + branches:
    if out is not None and not connected(out):
        continue                          # islanding outages are ignored
    set_state(out)
    f0 = flows(BG)                        # dc = 0
    f1 = flows(BG + 1000.0)               # dc = 1000
    for b in f0:
        if out is not None and b == out:
            continue
        a = f0[b]
        s = (f1[b] - a) / 1000.0          # slope per MW of datacenter load
        L = limits[b][0] if out is None else limits[b][1]
        if abs(s) < 1e-12:
            continue
        hi = max((-L - a) / s, (L - a) / s)
        if hi < upper:
            upper = hi
            binding = (out, b, a, s, L)

print('binding:', binding)
print('max datacenter power =', upper)

# verification of feasibility / optimality
def check(dc):
    P = BG + dc
    set_state()
    f = flows(P)
    worst_n = max(abs(f[b]) - limits[b][0] for b in f)
    worst_e = -1e9
    for out in branches:
        if not connected(out):
            continue
        set_state(out)
        f = flows(P)
        for b in f:
            if b == out:
                continue
            worst_e = max(worst_e, abs(f[b]) - limits[b][1])
    set_state()
    return worst_n, worst_e

for dc in (upper - 1e-3, upper):
    print('dc=%.6f  normal/excess=%.3e  n-1/excess=%.3e' % ((dc,) + check(dc)))
print('dc=%.6f  normal/excess=%.3e  n-1/excess=%.3e' % ((upper + 0.01,) + check(upper + 0.01)))

json.dump({"value": round(float(upper), 3)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(solver)
exec(compile(solver,'solve.py','exec'))
