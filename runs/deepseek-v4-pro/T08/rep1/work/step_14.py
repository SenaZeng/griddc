import json
import numpy as np
import pandas as pd
import pandapower as pp
from scipy.optimize import linprog

# Load data
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

T = 24
bus_dc = 22
load_bus = net.load.groupby('bus')['p_mw'].sum()
B = float(load_bus.sum())
total_cap = float(gens.p_max_mw.sum())
cap_bus = gens.groupby('bus')['p_max_mw'].sum()
h = profile['h'].values.astype(float)

n_bus = len(net.bus)
L0 = np.zeros(n_bus)
for b, v in load_bus.items():
    L0[int(b)] = v
cap = np.zeros(n_bus)
for b, v in cap_bus.items():
    cap[int(b)] = v
e_dc = np.zeros(n_bus)
e_dc[bus_dc] = 1.0

# Build PTDF columns for each bus.  Each column is the branch flow change
# caused by adding 1 MW load at that bus (slack at the original ext_grid bus).
# We use a zero-injection network.
net0 = pp.from_json('network.json')
net0.load['p_mw'] = 0.0
net0.load['q_mvar'] = 0.0
net0.sgen['p_mw'] = 0.0
net0.sgen['q_mvar'] = 0.0
net0.gen['p_mw'] = 0.0
net0.gen['vm_pu'] = 1.0

def dc_flows(n):
    pp.rundcpp(n, trafo_model='pi', check_connectivity=False, init='flat')
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

PTDF = np.zeros((len(net0.line) + len(net0.trafo), n_bus))
for b in range(n_bus):
    n = pp.from_json('network.json')
    n.load['p_mw'] = 0.0
    n.load['q_mvar'] = 0.0
    n.sgen['p_mw'] = 0.0
    n.sgen['q_mvar'] = 0.0
    n.gen['p_mw'] = 0.0
    n.gen['vm_pu'] = 1.0
    pp.create_load(n, b, p_mw=1.0, q_mvar=0.0)
    PTDF[:, b] = dc_flows(n)

# For a balanced bus-injection vector inj (generation minus load),
# flow = -PTDF @ inj, because PTDF columns were obtained for a +1 MW load.
L = limits['normal_mw'].values.astype(float)

# Hourly flow: base_flow[t,k] + coef[k] * q[t]
base_flow = np.zeros((T, len(L)))
for t in range(T):
    inj = cap / total_cap * (B * h[t]) - L0 * h[t]
    base_flow[t, :] = -PTDF @ inj
coef = -PTDF @ (cap / total_cap - e_dc)

# ---------- rigid ----------
upper = []
for t in range(T):
    for k, c in enumerate(coef):
        base = base_flow[t, k]
        lim = L[k]
        if c > 0:
            upper.append((lim - base) / c)
        elif c < 0:
            upper.append((lim + base) / (-c))
        # c == 0 is fine as base already within limits
rigid_value = min(min(upper), float(np.min(total_cap - B * h)))
assert rigid_value >= 0

# ---------- flexible LP ----------
# Variables: [P, d(0..23), r(0..23)]
N = 1 + 2 * T
P_idx = 0
def d_idx(t): return 1 + t
def r_idx(t): return 25 + t

A = []
b = []
Aeq = []
beq = []

def add_ineq(row, rhs):
    A.append(row)
    b.append(rhs)

def empty():
    return [0.0] * N

for t in range(T):
    # 0 <= d <= 0.3 P
    row = empty(); row[P_idx] = -0.3; row[d_idx(t)] = 1.0; add_ineq(row, 0)
    # 0 <= r <= 0.15 P
    row = empty(); row[P_idx] = -0.15; row[r_idx(t)] = 1.0; add_ineq(row, 0)
    # q = P - d + r >= 0
    row = empty(); row[P_idx] = -1.0; row[d_idx(t)] = 1.0; row[r_idx(t)] = -1.0; add_ineq(row, 0)
    # total generation <= total capacity  ->  P - d + r <= total_cap - B*h
    row = empty(); row[P_idx] = 1.0; row[d_idx(t)] = -1.0; row[r_idx(t)] = 1.0
    add_ineq(row, float(total_cap - B * h[t]))
    # R(t) <= C(t)
    row = empty()
    for s in range(t + 1):
        row[r_idx(s)] += 1.0
        row[d_idx(s)] -= 1.0
    add_ineq(row, 0)
    # R(t) >= C(t-4)  (C(<=0)=0)
    if t >= 4:
        row = empty()
        for s in range(t + 1):
            row[r_idx(s)] -= 1.0
        for s in range(0, t - 4 + 1):
            row[d_idx(s)] += 1.0
        add_ineq(row, 0)
    # branch limits
    for k, c in enumerate(coef):
        base = base_flow[t, k]
        lim = L[k]
        # base + c q <= lim
        row = empty(); row[P_idx] = c; row[d_idx(t)] = -c; row[r_idx(t)] = c
        add_ineq(row, lim - base)
        # -base - c q <= lim
        row = empty(); row[P_idx] = -c; row[d_idx(t)] = c; row[r_idx(t)] = -c
        add_ineq(row, lim + base)

# R(T) = C(T)
row = empty()
for t in range(T):
    row[r_idx(t)] += 1.0
    row[d_idx(t)] -= 1.0
Aeq.append(row)
beq.append(0.0)

res = linprog([-1.0] + [0.0] * (N - 1),
              A_ub=np.array(A), b_ub=np.array(b),
              A_eq=np.array(Aeq), b_eq=np.array(beq),
              bounds=[(0, None)] * N, method='highs')
assert res.success
P_opt = float(res.x[P_idx])

# Numeric sanity check of the optimal schedule with pandapower.
d = res.x[1:25]
r = res.x[25:49]
q = P_opt - d + r
for t in range(T):
    assert -1e-9 <= d[t] <= 0.3 * P_opt + 1e-9
    assert -1e-9 <= r[t] <= 0.15 * P_opt + 1e-9
    assert q[t] >= -1e-9
assert abs(r.sum() - d.sum()) <= 1e-9
for t in range(T):
    C = d[:t+1].sum()
    R = r[:t+1].sum()
    C_delay = d[:max(0, t-4+1)].sum() if t >= 4 else 0.0
    assert R - C <= 1e-9 and C_delay - R <= 1e-9
for t in range(T):
    for k, c in enumerate(coef):
        flow = base_flow[t, k] + c * q[t]
        assert abs(flow) <= L[k] + 1e-7

answer = {"value": P_opt, "rigid_value": rigid_value}
with open('answer.json', 'w') as f:
    json.dump(answer, f, indent=2)
print(answer)
