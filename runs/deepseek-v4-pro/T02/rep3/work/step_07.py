import pandapower as pp, pandas as pd, numpy as np
import copy, json

net = pp.from_json('network.json')
slack_bus = int(net.ext_grid.bus.iloc[0])
print('slack', slack_bus)

def make_zero_net():
    n = copy.deepcopy(net)
    # zero all loads, gens, sgens
    n.load['p_mw'] = 0.0
    n.load['q_mvar'] = 0.0
    n.gen['p_mw'] = 0.0
    n.sgen['p_mw'] = 0.0
    n.sgen['q_mvar'] = 0.0
    # ext_grid p_mw? in pandapower ext_grid has no p_mw normally, only vm_pu. Actually net.ext_grid columns no p_mw.
    return n

def run_dc(n):
    # ensure ext_grid exists; runpp
    pp.rundcpp(n, trafo_model='pi', recycle=None)
    return n

base = make_zero_net()
run_dc(base)
print('base line flows', base.res_line.p_from_mw.values)
print('base trafo flows', base.res_trafo.p_from_mw.values)
print('base ext_grid p', base.res_ext_grid.p_mw.values)
print('base bus va', base.res_bus.va_degree.values)

# compute PTDF
buses = net.bus.index.tolist()
non_slack = [b for b in buses if b != slack_bus]
n_branch = len(net.line) + len(net.trafo)
ptdf = np.zeros((n_branch, len(buses)))
for i, bus in enumerate(non_slack):
    n = make_zero_net()
    # add sgen at bus i +1 MW, load at slack +1 MW
    pp.create_sgen(n, bus=bus, p_mw=1.0, q_mvar=0.0, name='ptdf_sgen')
    pp.create_load(n, bus=slack_bus, p_mw=1.0, q_mvar=0.0, name='ptdf_load')
    run_dc(n)
    flows = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_from_mw.values])
    ptdf[:, bus] = flows
# slack column stays zero
print('PTDF shape', ptdf.shape)
print('PTDF first rows')
print(ptdf[:5])
print('PTDF slack column sum', ptdf[:, slack_bus].sum())
# Save
np.save('ptdf.npy', ptdf)
# verify for a known net injection balance: base case with actual loads and original gen? Let's compare flows from superposition vs rundcpp for a random dispatch.
print('buses', buses)
print('branch count', n_branch)
