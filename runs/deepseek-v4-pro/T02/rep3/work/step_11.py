import pandapower as pp, pandas as pd, numpy as np
import json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
x = np.load('opt_x.npy')
Pdc = float(x[0]); p = x[1:]
print('Pdc', Pdc)

# Set load: h=1 so keep net.load p_mw. Add data center load at bus 8.
# Existing load at bus 8 already 182.6125, add Pdc
net.load.loc[net.load['bus']==8, 'p_mw'] += Pdc  # actually only one? But if multiple add each? Let's check count bus 8
print('loads at bus8 before', net.load[net.load.bus==8])
# Better use create_load additional to not alter multiple; but above modifies all loads at bus8 by adding Pdc to each if multiple, wrong. Let's reload.
net = pp.from_json('network.json')
pp.create_load(net, bus=8, p_mw=Pdc, q_mvar=0.0, name='datacenter')
# Set gen dispatch for gen rows
for i,row in gens.iterrows():
    gid = row.gen_id
    val = float(p[i])
    if gid.startswith('gen_'):
        idx = int(gid.split('_')[1])
        net.gen.at[idx,'p_mw'] = val
    elif gid.startswith('sgen_'):
        idx = int(gid.split('_')[1])
        net.sgen.at[idx,'p_mw'] = val
    elif gid == 'ext_grid_0':
        # Cannot set ext_grid p_mw; maybe add? We'll just record expected and later compare res_ext_grid.
        pass
print('gen p set')
print(net.gen[['bus','p_mw']])
print(net.sgen[['bus','p_mw']])
# Run dc
pp.rundcpp(net, trafo_model='pi')
print('res_ext_grid', net.res_ext_grid[['p_mw']])
print('expected ext_grid p', 197.0)
flow_line = net.res_line.p_from_mw.values
flow_trafo = net.res_trafo.p_hv_mw.values
flows = np.concatenate([flow_line, flow_trafo])
norm = limits.normal_mw.values
print('branch flows and limits:')
for k in range(len(norm)):
    status='OK' if abs(flows[k]) <= norm[k]+1e-6 else 'VIOLATION'
    print(k, limits.branch_id[k], 'flow', flows[k], 'limit', norm[k], 'margin', norm[k]-abs(flows[k]), status)
print('max abs flow', np.max(np.abs(flows)))
print('violation count', np.sum(np.abs(flows) > norm + 1e-5))
# Check power balance from gen sgen ext vs load
total_gen = net.gen.p_mw.sum() + net.sgen.p_mw.sum() + net.res_ext_grid.p_mw.sum()
total_load = net.load.p_mw.sum()
print('total gen (incl ext result)', total_gen, 'total load', total_load, 'diff', total_gen-total_load)
print('data center load', Pdc)
