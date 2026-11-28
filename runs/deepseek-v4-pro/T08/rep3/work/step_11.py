import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, BUS_I
from pandapower.pypower.idx_brch import F_BUS, T_BUS, BR_X, BR_STATUS, TAP, SHIFT, BR_R, RATE_A
import scipy.sparse as sp

net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus = ppc['bus']; branch = ppc['branch']
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, branch, return_csr=True)
nb = bus.shape[0]; nl = branch.shape[0]
slack = int(np.where(bus[:, BUS_TYPE] == 3)[0][0])
print('slack', slack)
non_slack = [i for i in range(nb) if i != slack]
Bred = Bbus[np.ix_(non_slack, non_slack)].toarray()
Bf_ns = Bf[:, non_slack].toarray()
# PTDF: flows = Bf_ns @ theta_ns; P_ns = Bred @ theta_ns (no shift)
# theta_ns = inv(Bred) P_ns
Binv = np.linalg.inv(Bred)
PTDF = np.zeros((nl, nb))
PTDF[:, non_slack] = Bf_ns @ Binv
# slack col stays 0
print('PTDF shape', PTDF.shape)
print('row sums (should ~0):', PTDF.sum(axis=1).min(), PTDF.sum(axis=1).max())
print('first PTDF row', PTDF[0])
# pmax per bus from generators.csv
units = pd.read_csv('generators.csv')
print(units.head(), units.shape)
pmax_bus = units.groupby('bus')['p_max_mw'].sum()
pmax_by_bus = np.zeros(nb)
for b,v in pmax_bus.items():
    pmax_by_bus[int(b)] = v
print('pmax_by_bus', pmax_by_bus)
print('total pmax', pmax_by_bus.sum())
# background loads from net.load, sum per bus
bg = np.zeros(nb)
for _,row in net.load.iterrows():
    bg[int(row['bus'])] += row['p_mw']
print('bg sum', bg.sum(), 'bus22 bg?', bg[22])
# But net.load only 17 buses; ppc bus PD includes load as negative? p_mw positive. ok.

# coefficients per branch:
Pmax_total = pmax_by_bus.sum()
B_total = bg.sum()
e22 = np.zeros(nb); e22[22]=1.0
# a_bg = PTDF @ (pmax_by_bus*B_total/Pmax_total - bg)
# a_dc = PTDF @ (pmax_by_bus/Pmax_total - e22)
a_bg = PTDF @ (pmax_by_bus*B_total/Pmax_total - bg)
a_dc = PTDF @ (pmax_by_bus/Pmax_total - e22)
print('a_bg range', a_bg.min(), a_bg.max())
print('a_dc range', a_dc.min(), a_dc.max())
# print lines coefficients
limits = pd.read_csv('limits.csv')
print(limits.head())
# branch order: line_0..line_32, trafo_0..trafo_4
for i,(name) in enumerate(limits['branch_id']):
    if i<5 or i>=33:
        print(name, 'limit', limits.loc[i,'normal_mw'], 'a_bg', a_bg[i], 'a_dc', a_dc[i])
