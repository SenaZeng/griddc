with open('solve.py','w') as f:
    f.write('''#!/usr/bin/env python3
"""Solve T02: max data center load at bus 8 with DC-OPF (rule B)."""
import json
import numpy as np
import pandas as pd
import pandapower as pp
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
slack_bus = int(net.ext_grid.bus.iloc[0])
buses = list(net.bus.index)
bus_idx = {b: i for i, b in enumerate(buses)}
n_bus = len(buses)
n_br = len(limits)
n_gen = len(gens)

# Background loads, h=1
load = np.zeros(n_bus)
for _, r in net.load.iterrows():
    load[bus_idx[int(r.bus)]] += r.p_mw
total_load = load.sum()

# PTDF w.r.t. ext_grid slack bus, computed with pandapower.rundcpp.
def zero_net():
    n = pp.from_json('network.json')
    n.load['p_mw'] = 0.0
    n.load['q_mvar'] = 0.0
    n.gen['p_mw'] = 0.0
    n.sgen['p_mw'] = 0.0
    n.sgen['q_mvar'] = 0.0
    return n

ptdf = np.zeros((n_br, n_bus))
for b in buses:
    if b == slack_bus:
        continue
    n = zero_net()
    pp.create_sgen(n, bus=b, p_mw=1.0, q_mvar=0.0)
    pp.create_load(n, bus=slack_bus, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(n)
    ptdf[:, bus_idx[b]] = np.concatenate([
        n.res_line.p_from_mw.values,
        n.res_trafo.p_hv_mw.values,
    ])

gen_bus = gens.bus.map(lambda b: bus_idx[int(b)]).values
A_gen = ptdf[:, gen_bus]                # branch flows per generator injection
coef_dc = -ptdf[:, bus_idx[8]]          # injection at bus 8 is -P_dc
base_flow_load = ptdf @ load
lim = limits.normal_mw.values

# Variables: [P_dc, p_g]
c = np.zeros(n_gen + 1)
c[0] = -1.0
bounds = [(0.0, None)] + [(0.0, float(v)) for v in gens.p_max_mw.values]
A_eq = np.zeros((1, n_gen + 1))
A_eq[0, 0] = -1.0
A_eq[0, 1:] = 1.0
b_eq = [total_load]
A_ub = np.zeros((2 * n_br, n_gen + 1))
b_ub = np.zeros(2 * n_br)
for k in range(n_br):
    A_ub[2*k, 0] = coef_dc[k]
    A_ub[2*k, 1:] = A_gen[k, :]
    b_ub[2*k] = lim[k] + base_flow_load[k]
    A_ub[2*k+1, 0] = -coef_dc[k]
    A_ub[2*k+1, 1:] = -A_gen[k, :]
    b_ub[2*k+1] = lim[k] - base_flow_load[k]

res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
              bounds=bounds, method='highs')
assert res.success
x = res.x
Pdc = float(x[0])
dispatch = {row.gen_id: float(x[1+i]) for i, row in gens.iterrows()}
with open('answer.json', 'w') as f:
    json.dump({'value': Pdc, 'dispatch': dispatch}, f, indent=2)
print('Pdc =', Pdc)
print('sum dispatch =', sum(dispatch.values()))
''')
print('solve.py written')
