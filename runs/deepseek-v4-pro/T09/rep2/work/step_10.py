import numpy as np, pandas as pd, pandapower as pp, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, csr_matrix

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
A = np.load('A.npy')
buses = list(net.bus.index)
S = gens['p_max_mw'].sum()
G = gens.groupby('bus')['p_max_mw'].sum().to_dict()
L = net.load.groupby('bus')['p_mw'].sum()
B = L.sum()
Ldict = L.to_dict()
H = np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D = np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha = A @ H
beta = A @ D
h = lp['h'].values
T = len(h)
limits = lims['normal_mw'].values

# variable order: [P, d_1..d_T, r_1..r_T]
n = 1 + 2*T
c = np.zeros(n); c[0] = -1.0
# bounds: P>=0; d,r>=0
bounds = [(0, None)] + [(0, None)]*(2*T)
A_ub_rows = []; b_ub = []
# helper add row sparse? use list of (row coefs)
# We'll build using scipy sparse from COO or use dense? n=337, rows ~13000, dense 13000*337 = 4.4M fine (~35MB). Use dense for simplicity but could be okay.
# Let's build dense arrays maybe memory fine.
rows = []
# line constraints: beta_l*x -? x = P - d + r
# For each l,t:
#  beta_l*P - beta_l*d_t + beta_l*r_t <= Llim - alpha_l*h_t
# -beta_l*P + beta_l*d_t - beta_l*r_t <= Llim + alpha_l*h_t
for l in range(len(limits)):
    al = alpha[l]; bl = beta[l]; Llim = limits[l]
    for t, ht in enumerate(h):
        row = np.zeros(n)
        row[0] = bl
        row[1+t] = -bl
        row[1+T+t] = bl
        rows.append((row, Llim - al*ht))
        row2 = -row
        rows.append((row2, Llim + al*ht))
print('line rows', len(rows))
# delay upper R_t <= C_t for all t
for t in range(T):
    row = np.zeros(n)
    row[1:1+t+1] = -1.0
    row[1+T:1+T+t+1] = 1.0
    rows.append((row, 0.0))
# delay lower R_t >= C_{t-6} for t >= 6? t index 0 => C(t-6) with t (1-based).
for t1 in range(1, T+1):
    s = t1 - 6
    if s <= 0:
        continue
    # R_t1 >= C_s -> -R + C_s <=0
    row = np.zeros(n)
    row[1+T:1+T+t1] = -1.0  # -sum r up to t1
    row[1:1+s] = 1.0         # +sum d up to s
    rows.append((row, 0.0))
# d_t <= 0.3P -> d - 0.3P <=0
for t in range(T):
    row = np.zeros(n); row[0] = -0.3; row[1+t] = 1.0
    rows.append((row, 0.0))
# r_t <= 0.15P
for t in range(T):
    row = np.zeros(n); row[0] = -0.15; row[1+T+t] = 1.0
    rows.append((row, 0.0))
# gen capacity: P - d + r <= S - B*ht
for t, ht in enumerate(h):
    row = np.zeros(n); row[0]=1.0; row[1+t]=-1.0; row[1+T+t]=1.0
    rows.append((row, S - B*ht))
# equality final: sum r - sum d = 0
A_eq = np.zeros((1,n))
A_eq[0,1:1+T] = -1.0
A_eq[0,1+T:1+2*T] = 1.0
b_eq = [0.0]

A_ub = np.array([r for r,_ in rows])
b_ub = np.array([b for _,b in rows])
print('A_ub shape', A_ub.shape)
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.success, res.message, res.fun)
print('P max flexible', -res.fun)
if res.success:
    P = res.x[0]
    d = res.x[1:1+T]
    r = res.x[1+T:1+2*T]
    C = np.cumsum(d); R = np.cumsum(r)
    x = P - d + r
    print('P', P, 'max x', x.max(), 'min x', x.min())
    print('max d', d.max(), 'max r', r.max())
    print('final backlog', R[-1]-C[-1])
    # check constraints max line violations with x
    flows = alpha[:,None]*h[None,:] + beta[:,None]*x[None,:]
    viol = np.max(np.abs(flows) - limits[:,None], axis=1)
    print('max branch flow violation', viol.max(), 'branch', viol.argmax())
    print('binding branch', lims.branch_id[viol.argmax()], 'limit', limits[viol.argmax()])
    # find active line at some hour
    l = viol.argmax(); tt = np.argmax(np.abs(flows[l]) - limits[l])
    print('flow binding', flows[l,tt], 'limit', limits[l], 'hour', tt+1, 'h', h[tt], 'x', x[tt], 'alpha', alpha[l], 'beta', beta[l])
    np.savez('flex_sol.npz', P=P, d=d, r=r, x=x)
