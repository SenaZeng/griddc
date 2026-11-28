import json, numpy as np, pandas as pd
import pandapower as pp
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE
from scipy.optimize import linprog

# Load data
net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus = ppc['bus']; branch = ppc['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft = makeBdc(bus,branch)
nb = bus.shape[0]; nl = branch.shape[0]
slack = int(np.where(bus[:,BUS_TYPE]==3)[0][0])
ns = [i for i in range(nb) if i != slack]
Binv = np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF = np.zeros((nl,nb)); PTDF[:,ns] = Bf[:,ns].toarray() @ Binv

# pmax per bus
units = pd.read_csv('generators.csv')
pmax_by_bus = np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items():
    pmax_by_bus[int(b)] = v
Pmax_total = pmax_by_bus.sum()
# background load per bus
bg = np.zeros(nb)
for _,row in net.load.iterrows():
    bg[int(row['bus'])] += row['p_mw']
B_total = bg.sum()
e22 = np.zeros(nb); e22[22] = 1.0
a_bg = PTDF @ (pmax_by_bus*B_total/Pmax_total - bg)
a_dc = PTDF @ (pmax_by_bus/Pmax_total - e22)

limits = pd.read_csv('limits.csv')
normal = limits['normal_mw'].values.astype(float)
assert len(normal)==nl, (len(normal), nl)

hprof = pd.read_csv('load_profile.csv')
h = hprof['h'].values.astype(float)
T = 24

# Rigid value: max P with d=r=0
# For each branch,t: -limit <= a_bg*h + a_dc*P <= limit
upper_candidates = []
for k in range(nl):
    for t in range(T):
        L = normal[k]
        bgf = a_bg[k]*h[t]
        dc = a_dc[k]
        if dc > 1e-12:
            upper = (L - bgf)/dc
        elif dc < -1e-12:
            # dc*P <= L-bgf -> P >= (L-bgf)/dc (since negative flips); upper bound? actually P >= ..., not restrict max
            # lower constraints: dc*P >= -L-bgf -> P <= (-L-bgf)/dc
            upper = (-L - bgf)/dc
        else:
            # dc=0, flow constant; need |bgf| <= L else infeasible
            if abs(bgf) > L + 1e-9:
                raise Exception('infeasible dc=0 branch')
            continue
        upper_candidates.append(upper)
rigid_value = float(min(upper_candidates))
print('rigid_value', rigid_value)

# Flexible LP
# variables: P (0), d[0..23], r[0..23] => 1+2T
nvar = 1 + 2*T
idx_P = 0
idx_d = 1 + np.arange(T)
idx_r = 1 + T + np.arange(T)

# Objective: maximize P -> minimize -P
c = np.zeros(nvar); c[idx_P] = -1.0

A_ub = []
b_ub = []

# flow constraints
for t in range(T):
    for k in range(nl):
        L = normal[k]
        bgf = a_bg[k]*h[t]
        dc = a_dc[k]
        # row flow <= L: dc*P - dc*d_t + dc*r_t <= L - bgf
        row = np.zeros(nvar); row[idx_P] = dc; row[idx_d[t]] = -dc; row[idx_r[t]] = dc
        A_ub.append(row); b_ub.append(L - bgf)
        # row flow >= -L: -dc*P + dc*d_t - dc*r_t <= L + bgf
        row = np.zeros(nvar); row[idx_P] = -dc; row[idx_d[t]] = dc; row[idx_r[t]] = -dc
        A_ub.append(row); b_ub.append(L + bgf)

# d and r upper bounds
for t in range(T):
    # d_t - 0.3 P <= 0
    row = np.zeros(nvar); row[idx_P] = -0.3; row[idx_d[t]] = 1.0
    A_ub.append(row); b_ub.append(0.0)
    # r_t - 0.15 P <= 0
    row = np.zeros(nvar); row[idx_P] = -0.15; row[idx_r[t]] = 1.0
    A_ub.append(row); b_ub.append(0.0)

# cumulative constraints: R_t - C_t <= 0 => sum_{s<=t} r_s - sum_{s<=t} d_s <= 0
for t in range(T):
    row = np.zeros(nvar)
    row[idx_d[:t+1]] = -1.0
    row[idx_r[:t+1]] = 1.0
    A_ub.append(row); b_ub.append(0.0)

# C(t-4) - R_t <=0 for t=1..T
for t in range(T):
    row = np.zeros(nvar)
    if t >= 4:
        row[idx_d[:t-4+1]] = 1.0  # indices 0..t-4
    row[idx_r[:t+1]] = -1.0
    A_ub.append(row); b_ub.append(0.0)

# equality R_T = C_T => sum d - sum r = 0
A_eq = np.zeros((1,nvar))
A_eq[0, idx_d] = 1.0
A_eq[0, idx_r] = -1.0
b_eq = np.array([0.0])

# bounds: P>=0 (maybe), d,r>=0. default 0..inf if set.
bounds = [(0, None)]*nvar

res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=b_eq,
              bounds=bounds, method='highs')
print(res.success, res.fun, res.message)
if not res.success:
    print(res)
P_opt = res.x[idx_P]
print('P_opt', P_opt)
print('d sum', res.x[idx_d].sum(), 'r sum', res.x[idx_r].sum())
print('d', res.x[idx_d])
print('r', res.x[idx_r])
print('D', P_opt - res.x[idx_d] + res.x[idx_r])

# Verify max flows at optimum
viol = []
for t in range(T):
    D = P_opt - res.x[idx_d[t]] + res.x[idx_r[t]]
    flows = a_bg*h[t] + a_dc*D
    viol.append((np.max(np.abs(flows)-normal), t))
print('max violation', max(v[0] for v in viol), 'at', [v for v in viol if v[0]>1e-6][:3])
print('answer tentative', {'value': P_opt, 'rigid_value': rigid_value})
