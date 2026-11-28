import numpy as np, pandas as pd, json
from scipy.optimize import linprog

M = np.load('M.npy'); load_b = np.load('load_b.npy'); G_b = np.load('G_b.npy')
limits = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
h = prof.sort_values('hour').h.values
T = len(h); nb = M.shape[1]; K = len(limits)
lim = limits.normal_mw.values
Ltot = load_b.sum(); Gtot = G_b.sum()
b22 = 22  # bus index equals position since buses 0..23

alpha = M @ (G_b*Ltot/Gtot - load_b)
beta  = M @ (G_b/Gtot) - M[:, b22]

# ---- rigid ----
ub = np.inf; lb = 0.0; ok=True
for k in range(K):
    for t in range(T):
        a = alpha[k]*h[t]; b = beta[k]
        if abs(b) < 1e-12:
            if abs(a) > lim[k]+1e-9: ok=False
        elif b > 0:
            ub = min(ub, (lim[k]-a)/b); lb = max(lb, (-lim[k]-a)/b)
        else:
            ub = min(ub, (-lim[k]-a)/b); lb = max(lb, (lim[k]-a)/b)
P_rigid = ub if (ok and ub>=lb) else None
print('rigid P =', P_rigid, 'lb', lb)

# ---- flexible LP ----
# x = [P, d_0..d_23, r_0..r_23]
n = 1+2*T
c = np.zeros(n); c[0] = -1.0
A=[]; b=[]
def row(coefs, rhs):
    r = np.zeros(n)
    for idx,v in coefs: r[idx]+=v
    A.append(r); b.append(rhs)
for k in range(K):
    for t in range(T):
        a = alpha[k]*h[t]; bt = beta[k]
        # bt*(P - d_t + r_t) <= lim - a
        row([(0,bt),(1+t,-bt),(1+T+t,bt)], lim[k]-a)
        # >= -lim - a  ->  -bt*(P-d+r) <= lim + a
        row([(0,-bt),(1+t,bt),(1+T+t,-bt)], lim[k]+a)
for t in range(T):
    row([(1+t,1),(0,-0.3)], 0.0)     # d <= 0.3P
    row([(1+T+t,1),(0,-0.15)], 0.0)  # r <= 0.15P
    row([(0,-1),(1+t,1),(1+T+t,-1)], 0.0)  # Pdc>=0
    # R(t) <= C(t)
    co = [(1+j,-1) for j in range(t+1)] + [(1+T+j,1) for j in range(t+1)]
    row(co, 0.0)
    # C(t-4) <= R(t) for t>=4 (0-based t index: t+1 hour; t-4 hour => index t-4)
    if t+1 > 4:
        co = [(1+j,1) for j in range(t-3)] + [(1+T+j,-1) for j in range(t+1)]
        row(co, 0.0)
# R(T)=C(T)
Aeq = np.zeros((1,n))
for j in range(T):
    Aeq[0,1+j] = 1; Aeq[0,1+T+j] = -1
res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=Aeq, b_eq=[0.0],
              bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]
print('flex P =', P)
print('d:', np.round(d,4))
print('r:', np.round(r,4))
Pdc = P - d + r
print('Pdc:', np.round(Pdc,4))
json.dump({'P_flex':float(P),'P_rigid':float(P_rigid),'d':d.tolist(),'r':r.tolist()}, open('sol.json','w'))