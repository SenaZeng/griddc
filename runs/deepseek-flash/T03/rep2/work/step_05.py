import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
print(gens.p_max_mw.sum(), net0.load.p_mw.sum())
print(gens.groupby(gens.gen_id.str.split('_').str[0]).p_max_mw.sum())

def set_dispatch(net, S, D=0.0):
    P = gens.p_max_mw.sum()
    # copy from template each time
    for e in ['gen','sgen','ext_grid']:
        net[e].p_mw = 0.0
    for _,r in gens.iterrows():
        kind,i = r.gen_id.split('_'); i=int(i)
        if kind=='ext_grid':
            net.ext_grid.at[i,'p_mw'] = r.p_max_mw/P*S
        else:
            net[kind].at[i,'p_mw'] = r.p_max_mw/P*S
    # datacenter load at bus 1: add as separate load
    net.load.p_mw = net0.load.p_mw.values  # h=1
    if D!=0:
        pp.create_load(net, 1, p_mw=D, name='dc')

def flows(net):
    pp.runpp(net, calculate_voltage_angles=False) if False else None
    pp.rundcpp(net)
    fl = list(net.res_line.p_from_mw.values) + list(net.res_trafo.p_hv_mw.values)
    return np.array(fl)

import copy
L = net0.load.p_mw.sum()
print('L',L)
nA = copy.deepcopy(net0); set_dispatch(nA, L, 0.0); f0 = flows(nA)
nB = copy.deepcopy(net0); set_dispatch(nB, L+1.0, 1.0); f1 = flows(nB)
d = f1-f0
print('f0', np.round(f0,4))
print('d ', np.round(d,4))
print('slack', nA.res_ext_grid.p_mw.values, nB.res_ext_grid.p_mw.values)
print('sum gen-load', nA.res_gen.p_mw.sum()+nA.res_sgen.p_mw.sum()+nA.res_ext_grid.p_mw.sum()-nA.res_load.p_mw.sum())
