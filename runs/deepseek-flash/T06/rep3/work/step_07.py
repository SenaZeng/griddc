code = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx

NET = pp.from_json('network.json')
GEN = pd.read_csv('generators.csv')
LIM = pd.read_csv('limits.csv')
PTOT = GEN.p_max_mw.sum()
PBG = NET.load.p_mw.sum()
BG_LOAD = NET.load.p_mw.values.copy()
NL, NT = len(NET.line), len(NET.trafo)

def unit_bus_pmax():
    d = {}
    for _,r in GEN.iterrows():
        d[r.bus] = d.get(r.bus,0.0) + r.p_max_mw
    return d

UB = unit_bus_pmax()

def apply(net, x):
    k = (PBG + x)/PTOT
    net.gen.p_mw = [GEN.at[i,'p_max_mw']*k for i in range(len(GEN)) if GEN.at[i,'gen_id'].startswith('gen')]
    # order matters: gen rows are first in csv matching net.gen index
    assert list(GEN.gen_id[:len(net.gen)])==['gen_%d'%i for i in range(len(net.gen))]
    net.gen['p_mw'] = [GEN.at[i,'p_max_mw']*k for i in range(len(net.gen))]
    net.sgen['p_mw'] = [GEN.at[len(net.gen)+i,'p_max_mw']*k for i in range(len(net.sgen))]
    net.ext_grid['p_mw'] = [GEN.at[len(net.gen)+len(net.sgen)+i,'p_max_mw']*k for i in range(len(net.ext_grid))]
    net.load['p_mw'] = BG_LOAD
    net.load.at[11,'p_mw'] = BG_LOAD[11] + x   # bus 13 is load index 11
    assert NET.load.at[11,'bus']==13

def flows(net):
    pp.rundcpp(net, check_connectivity=False)
    return np.concatenate([net.res_line.p_mw.values, net.res_trafo.p_mw.values])

def build():
    net = pp.from_json('network.json')
    return net

# verify load index for bus 13
print('load buses', list(NET.load.bus))
print('bg sum', PBG, 'ptot', PTOT)
net = build()
f0 = flows(net) if False else None
apply(net, 0.0); f0 = flows(net)
apply(net, 1.0); f1 = flows(net)
apply(net, 250.0); f250 = flows(net)
print('max linearity err', np.max(np.abs(f250 - (f0+250*(f1-f0)))))
print('max flow', np.max(np.abs(f0)))
'''
open('solve1.py','w').write(code)
print(1)
