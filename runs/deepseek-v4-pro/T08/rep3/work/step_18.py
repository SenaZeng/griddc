import json, numpy as np, pandas as pd, pandapower as pp
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE

# Build PTDF coefficients
net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus = ppc['bus']; branch = ppc['branch']
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, branch)
nb = bus.shape[0]; nl = branch.shape[0]
slack = int(np.where(bus[:, BUS_TYPE] == 3)[0][0])
ns = [i for i in range(nb) if i != slack]
Binv = np.linalg.inv(Bbus[np.ix_(ns, ns)].toarray())
PTDF = np.zeros((nl, nb)); PTDF[:, ns] = Bf[:, ns].toarray() @ Binv

units = pd.read_csv('generators.csv')
pmax = np.zeros(nb)
for b, v in units.groupby('bus')['p_max_mw'].sum().items():
    pmax[int(b)] = v
Pmax_total = pmax.sum()
bg = np.zeros(nb)
for _, row in net.load.iterrows():
    bg[int(row['bus'])] += row['p_mw']
B_total = bg.sum()
e22 = np.zeros(nb); e22[22] = 1.0
a_bg = PTDF @ (pmax * B_total / Pmax_total - bg)
a_dc = PTDF @ (pmax / Pmax_total - e22)
limits = pd.read_csv('limits.csv')
normal = limits['normal_mw'].values.astype(float)
h = pd.read_csv('load_profile.csv')['h'].values.astype(float)
T = 24

# Rigid exact: line_9 binding at h=1.0 (verified by LP)
k = 9; L = float(normal[k])
rigid = (L - a_bg[k] * 1.0) / a_dc[k]

# Flexible exact from active constraints:
# line_9 binding at hours 17(h=0.99),18(h=1),19(h=1); r at hours 20-23 = 0.15P;
# total deferred = 0.6P.
D17 = (L - a_bg[k] * 0.99) / a_dc[k]   # hour 17 data center power
D18 = (L - a_bg[k] * 1.0) / a_dc[k]    # hours 18,19
P = (D17 + 2 * D18) / 2.4
d = np.zeros(T)
d[16] = P - D17   # hour 17
d[17] = P - D18   # hour 18
d[18] = P - D18   # hour 19
r = np.zeros(T)
r[19] = 0.15 * P  # hour 20
r[20] = 0.15 * P  # hour 21
r[21] = 0.15 * P  # hour 22
r[22] = 0.15 * P  # hour 23

P = float(P); rigid = float(rigid)
# Rounding of schedule to avoid tiny negative? d/r tiny from floating; but no matter.

# Validate LP constraints for this schedule
C = np.cumsum(d); R = np.cumsum(r)
print('P', P, 'rigid', rigid)
print('d hours', [(i+1, float(d[i])) for i in np.where(np.abs(d)>1e-9)[0]])
print('r hours', [(i+1, float(r[i])) for i in np.where(np.abs(r)>1e-9)[0]])
print('C', C[-1], 'R', R[-1])
print('d upper ok', np.all(d <= 0.3*P + 1e-9), 'r upper ok', np.all(r <= 0.15*P + 1e-9))
print('R<=C', np.all(R <= C + 1e-9))
Cdelay = np.array([0.0]*T)
for t in range(T):
    if t >= 4:
        Cdelay[t] = C[t-4]
print('Cdelay<=R', np.all(Cdelay <= R + 1e-9))

# Actual pandapower validation for every hour
max_viol = 0.0
max_unit_viol = 0.0
for t in range(T):
    D = P - d[t] + r[t]
    total_load = B_total * h[t] + D
    # rule A individual outputs
    outputs = units['p_max_mw'].values * total_load / Pmax_total
    max_unit_viol = max(max_unit_viol, float((outputs - units['p_max_mw'].values).max()), float((-outputs).max()))
    inj = pmax * total_load / Pmax_total - bg * h[t] - e22 * D
    n2 = pp.from_json('network.json')
    n2.load['p_mw'] = 0.0; n2.load['q_mvar'] = 0.0
    n2.gen['p_mw'] = 0.0; n2.sgen['p_mw'] = 0.0; n2.ext_grid['p_mw'] = 0.0
    n2.ext_grid['min_p_mw'] = -9999.0; n2.ext_grid['max_p_mw'] = 9999.0
    for b in range(nb):
        if abs(inj[b]) > 1e-12:
            pp.create_sgen(n2, b, p_mw=float(inj[b]), q_mvar=0.0)
    pp.rundcpp(n2, trafo_model='pi', init='flat')
    flows = np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])
    viol = np.abs(flows) - normal
    max_viol = max(max_viol, float(viol.max()))
print('max branch violation MW', max_viol, 'max unit violation MW', max_unit_viol)

answer = {'value': P, 'rigid_value': rigid}
with open('answer.json', 'w') as f:
    json.dump(answer, f, indent=2)
print('wrote answer.json', answer)
