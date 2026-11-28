import pandapower as pp, numpy as np, pandas as pd, networkx as nx
from pandapower.converter.pypower import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import BR_STATUS
from scipy.sparse.linalg import splu

net = pp.from_json('network.json')
ppc = to_ppc(net, mode='pf', init='flat', check_connectivity=True)
bus, branch = ppc['bus'].copy(), ppc['branch'].copy()
nb = bus.shape[0]
ref = 12
print("ref bus type row:", bus[12])

def build_flow(branch_mat, ref=12):
    Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, branch_mat)
    Bbus = np.asarray(Bbus.todense()); Bf = np.asarray(Bf.todense())
    nonref = [i for i in range(nb) if i != ref]
    Br = Bbus[np.ix_(nonref, nonref)]
    inv = np.linalg.inv(Br)
    A = np.zeros((Bf.shape[0], nb))
    for k, j in enumerate(nonref):
        th = np.zeros(nb); th[nonref] = inv[:, k]
        A[:, j] = Bf @ th
    # phase shift injections: flows = A@P + (Pfinj - Bf_red @ inv @ Pbusinj_nonref)
    const = Pfinj - Bf[:, nonref] @ inv @ Pbusinj[nonref]
    return A, const

A0, c0 = build_flow(branch)
print(np.abs(c0).max())

# validate vs rundcpp
import copy
loads = net.load[['bus','p_mw']].values
Pg = np.array([5.0]*33)
units = pd.read_csv('generators.csv')
P = np.zeros(nb)
for i,r in units.iterrows():
    P[int(r['bus'])] += Pg[i]
for b,p in loads:
    P[int(b)] -= p
flow_model = A0 @ P + c0
# rundcpp check
net2 = pp.from_json('network.json')
net2.load['p_mw'] = 0.0
net2.sgen['p_mw'] = 0.0
net2.gen['p_mw'] = 0.0
# add sgen for injections
for b in range(nb):
    if abs(P[b])>0:
        pp.create_sgen(net2, b, p_mw=P[b])
pp.rundcpp(net2)
fl = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print(np.abs(fl - flow_model).max())
