import pandapower as pp, numpy as np, pandas as pd, json
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_I, PD
from pandapower.pypower.idx_brch import F_BUS, T_BUS, PF, PT

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)

# base load per bus (index)
nb = len(net.bus)
busidx = net.bus.index.values
load_base = np.zeros(nb)
for _, r in net.load.iterrows():
    load_base[int(r.bus)] += r.p_mw * r.scaling
Lbg = load_base.sum()

G_b = np.zeros(nb)
for _, r in gens.iterrows():
    G_b[int(r.bus)] += r.p_max_mw
G = G_b.sum()
share = G_b / G
print('Lbg', Lbg, 'G', G, 'h range', h.min(), h.max())

# build Bdc from ppc
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
ppc, ppci = _pd2ppc(net)
baseMVA = ppci['baseMVA']
Bbus, Bf, Pbusinj, Pfinj = makeBdc(baseMVA, ppci['bus'], ppci['branch'])
print('Pfinj nonzero?', np.max(np.abs(Pfinj)), 'Pbusinj', np.max(np.abs(Pbusinj)))
# mapping ppci bus order
busorder = ppci['bus'][:, BUS_I].astype(int)  # these are internal indices; check lookup
print(busorder)
print(net.bus.index.values)