import json, numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

res = json.load(open('coef.json'))
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
P=158.4; T=168; phi=0.3; rho=0.15; D=6
hs = prof.h.values

lo = np.full(T, 0.0); hi = np.full(T, 1e6)
for key, sc in res.items():
    for _,row in limits.iterrows():
        bid = row.branch_id
        if bid == key:  # outaged branch itself
            continue
        if bid not in sc['A']:
            continue
        A = sc['A'][bid]; B = sc['B'][bid]
        lim = row.normal_mw if key=='base' else row.emergency_mw
        for t in range(T):
            c = hs[t]*A
            if abs(B) < 1e-12:
                if abs(c) > lim + 1e-9:
                    print('INFEASIBLE fixed', key, bid, t, c, lim)
                continue
            x1 = (-lim - c)/B; x2 = (lim - c)/B
            l, u = min(x1,x2), max(x1,x2)
            if l > lo[t]: lo[t] = l
            if u < hi[t]: hi[t] = u

print('lo range', lo.min(), lo.max())
print('hi range', hi.min(), hi.max())
print('any lo>hi?', np.any(lo>hi))
np.save('lo.npy', lo); np.save('hi.npy', hi)
# show tight hours
for t in range(T):
    if lo[t] > P - phi*P - 1e-9 or hi[t] < P:
        pass
print('hours where hi<P:', np.sum(hi<P), 'hours where lo>P-47.52:', np.sum(lo>P-phi*P))
print('hours where hi < P-47.52 (must defer):', np.sum(hi < P-phi*P))
print('hours where lo > P (must recover):', np.sum(lo > P))
print('hours where lo > P+23.76:', np.sum(lo > P+rho*P))