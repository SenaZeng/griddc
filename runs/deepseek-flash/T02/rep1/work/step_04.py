import pandapower as pp, numpy as np, pandas as pd, json, copy

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = 1.0

buses = list(net.bus.index)
print(len(buses), buses)

# base network for PTDF: zero all injections
nb = net.bus.copy()
# zero loads, gens, sgen
net0 = copy.deepcopy(net)
net0.load['p_mw'] = 0.0
net0.load['q_mvar'] = 0.0
net0.gen['p_mw'] = 0.0
net0.sgen['p_mw'] = 0.0
net0.sgen['q_mvar'] = 0.0
net0.ext_grid['vm_pu']=1.0
pp.rundcpp(net0)
print(net0.res_bus.p_mw.values)
print(net0.res_line.p_from_mw.values[:5], net0.res_trafo.p_hv_mw.values)
