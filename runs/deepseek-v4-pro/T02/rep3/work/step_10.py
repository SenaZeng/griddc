import pandapower as pp, pandas as pd, numpy as np
from scipy.optimize import linprog
import json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
ptdf = np.load('ptdf.npy')
buses = net.bus.index.tolist()
slack_bus = int(net.ext_grid.bus.iloc[0])
bus_index = {b:i for i,b in enumerate(buses)}
n_bus = len(buses)
n_gen = len(gens)
n_br = len(limits)

# Load vector by bus index
load_by_bus = np.zeros(n_bus)
for _,row in net.load.iterrows():
    load_by_bus[bus_index[int(row.bus)]] += row.p_mw
total_load = load_by_bus.sum()
print('total_load', total_load)

# gen bus indices
gen_bus_idx = gens.bus.map(lambda b: bus_index[int(b)]).values
p_max = gens.p_max_mw.values.astype(float)
print('gens buses', gen_bus_idx)
print('p_max', p_max)

# ptdf gen matrix: rows branch, cols gen
A_gen = ptdf[:, gen_bus_idx]  # n_br x n_gen
dc_col = ptdf[:, bus_index[8]]  # branch sensitivities to Pdc injection? Injection at bus 8 is -Pdc, so flow contribution = -ptdf[:,8]*Pdc. Let's define coef = -dc_col.
coef_dc = -dc_col
base_load_flow = ptdf @ load_by_bus  # flow due to loads only (withdrawal positive)
print('base_load_flow range', base_load_flow.min(), base_load_flow.max())

normal_limits = limits.normal_mw.values.astype(float)

# Variables: [Pdc, p_g1...p_gN]
# minimize -Pdc
c = np.zeros(n_gen+1)
c[0] = -1.0

# Bounds
bounds = [(0, None)] + [(0, p_max[i]) for i in range(n_gen)]

# Equality: sum p_g - Pdc = total_load
A_eq = np.zeros((1, n_gen+1))
A_eq[0,0] = -1.0
A_eq[0,1:] = 1.0
b_eq = [total_load]

# Inequality: for each branch two constraints
# flow = A_gen @ p_g + coef_dc * Pdc - base_load_flow
# flow <= limit -> A_gen p_g + coef_dc Pdc <= limit + base_load_flow
# -flow <= limit -> -A_gen p_g - coef_dc Pdc <= limit - base_load_flow
A_ub = np.zeros((2*n_br, n_gen+1))
b_ub = np.zeros(2*n_br)
for k in range(n_br):
    A_ub[2*k,0] = coef_dc[k]
    A_ub[2*k,1:] = A_gen[k,:]
    b_ub[2*k] = normal_limits[k] + base_load_flow[k]
    A_ub[2*k+1,0] = -coef_dc[k]
    A_ub[2*k+1,1:] = -A_gen[k,:]
    b_ub[2*k+1] = normal_limits[k] - base_load_flow[k]

res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('success', res.success, res.status, res.message)
print('optimal Pdc', -res.fun)
print('fun', res.fun)
x = res.x
Pdc = x[0]
p_dispatch = x[1:]
print('Pdc', Pdc)
print('sum gen', p_dispatch.sum(), 'total load+Pdc', total_load+Pdc)
# Check bounds
print('max violations bounds', (p_dispatch > p_max + 1e-7).sum(), (p_dispatch < -1e-7).sum())
# Compute flows
flow = A_gen @ p_dispatch + coef_dc*Pdc - base_load_flow
print('flow abs max', np.max(np.abs(flow)))
print('limit min margin', np.min(normal_limits - np.abs(flow)))
print('violations', np.where(np.abs(flow) > normal_limits + 1e-6)[0])
# print dispatch nonzero
for i,row in gens.iterrows():
    val = p_dispatch[i]
    if val > 1e-6 or p_max[i]==0:
        print(row.gen_id, 'bus', row.bus, 'p', val, 'max', p_max[i])
# save
np.save('opt_x.npy', x)
