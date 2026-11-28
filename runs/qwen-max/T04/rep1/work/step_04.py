import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

nb = len(net.bus)
nl = len(net.line); nt = len(net.trafo); nbrc = nl+nt
assert nbrc == len(lim)

ppc, ppci = _pd2ppc(net)
baseMVA = ppci['baseMVA']
Bbus, Bf, Pbusinj, Pfinj = makeBdc(baseMVA, ppci['bus'], ppci['branch'])
print('Pbusinj max', abs(Pbusinj).max(), 'Pfinj max', abs(Pfinj).max())
# branch bus mapping check: ppci branch order lines then trafos
f = ppci['branch'][:,0].astype(int); t = ppci['branch'][:,1].astype(int)
# ppci bus ordering: pandapower keeps bus index order usually; check via lookup
from pandapower.pypower.idx_bus import BUS_I
# build mapping ppc internal bus number -> original index
lookup = net._pd2ppc_lookups['bus']
inv = np.argsort(lookup)  # internal order -> original bus idx
fbus = inv[f]; tbus = inv[t]
exp_f = list(net.line.from_bus.astype(int))+list(net.trafo.hv_bus.astype(int))
exp_t = list(net.line.to_bus.astype(int))+list(net.trafo.lv_bus.astype(int))
print('mapping ok:', list(fbus)==exp_f, list(tbus)==exp_t)

Bbus = Bbus.toarray(); Bf = Bf.toarray()
slack = 12
keep = [i for i in range(nb) if i!=slack]
Br = Bbus[np.ix_(keep,keep)]
Bri = np.linalg.inv(Br)
PTDF = np.zeros((nbrc, nb))
PTDF[:,keep] = Bf[:,keep] @ Bri

# sanity check vs rundcpp with random balanced injection
rng = np.random.default_rng(0)
net2 = pp.from_json('network.json')
net2.gen.p_mw = rng.uniform(0,50,len(net2.gen))
net2.sgen.p_mw = rng.uniform(0,50,len(net2.sgen))
inj = np.zeros(nb)
for b,p in zip(net2.gen.bus, net2.gen.p_mw): inj[int(b)] += p
for b,p in zip(net2.sgen.bus, net2.sgen.p_mw): inj[int(b)] += p
ld = net2.load.groupby('bus').p_mw.sum()
for b,p in ld.items(): inj[int(b)] -= p
# ext_grid balances
inj[12] += -(inj.sum())
pp.rundcpp(net2)
fpp = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
fmy = PTDF @ inj
print('PTDF vs rundcpp max diff:', np.abs(fpp-fmy).max())
np.save('PTDF.npy', PTDF)