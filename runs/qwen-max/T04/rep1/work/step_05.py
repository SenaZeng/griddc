import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.auxiliary import _init_pp_options

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

nb = len(net.bus); nl = len(net.line); nt = len(net.trafo); nbrc = nl+nt
_init_pp_options(net, mode='dc')
ppc, ppci = _pd2ppc(net)
baseMVA = ppci['baseMVA']
Bbus, Bf, Pbusinj, Pfinj = makeBdc(baseMVA, ppci['bus'], ppci['branch'])
print('Pbusinj max', abs(Pbusinj).max(), 'Pfinj max', abs(Pfinj).max())
f = ppci['branch'][:,0].astype(int); t = ppci['branch'][:,1].astype(int)
lookup = net._pd2ppc_lookups['bus']
inv = np.argsort(lookup)
fbus = inv[f]; tbus = inv[t]
exp_f = list(net.line.from_bus.astype(int))+list(net.trafo.hv_bus.astype(int))
exp_t = list(net.line.to_bus.astype(int))+list(net.trafo.lv_bus.astype(int))
print('mapping ok:', list(fbus)==exp_f, list(tbus)==exp_t)

Bbus = Bbus.toarray(); Bf = Bf.toarray()
slack = 12
keep = [i for i in range(nb) if i!=slack]
Bri = np.linalg.inv(Bbus[np.ix_(keep,keep)])
PTDF = np.zeros((nbrc, nb))
PTDF[:,keep] = Bf[:,keep] @ Bri

rng = np.random.default_rng(0)
net2 = pp.from_json('network.json')
net2.gen.p_mw = rng.uniform(0,50,len(net2.gen))
net2.sgen.p_mw = rng.uniform(0,50,len(net2.sgen))
inj = np.zeros(nb)
for b,p in zip(net2.gen.bus, net2.gen.p_mw): inj[int(b)] += p
for b,p in zip(net2.sgen.bus, net2.sgen.p_mw): inj[int(b)] += p
for b,p in net2.load.groupby('bus').p_mw.sum().items(): inj[int(b)] -= p
inj[12] += -(inj.sum())
pp.rundcpp(net2)
fpp = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
fmy = PTDF @ inj
print('PTDF vs rundcpp max diff:', np.abs(fpp-fmy).max())
np.save('PTDF.npy', PTDF)
np.save('fbus.npy', fbus); np.save('tbus.npy', tbus)