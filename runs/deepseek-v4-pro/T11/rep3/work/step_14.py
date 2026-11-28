import numpy as np, json
sol=np.load('lp_solution.npz'); d=sol['d']; r=sol['r']; q=sol['q']
P=158.4; T=len(d)
print('d bounds', d.min(), d.max(), 'limit', 0.3*P)
print('r bounds', r.min(), r.max(), 'limit', 0.15*P)
print('q min', q.min(), 'qmax', q.max(), 'P', P)
C=np.cumsum(d); R=np.cumsum(r)
viol_R_C=np.max(R-C)
viol_C6_R=np.max(np.array([C[t-6] if t>=6 else 0 for t in range(T)]) - R)  # wait indexing
# proper
maxv=0
for t in range(T):
    C6 = C[t-6] if t>=6 else 0
    if R[t] > C[t] + 1e-9 or C6 > R[t] + 1e-9:
        print('viol', t+1, C6, R[t], C[t])
        maxv=max(maxv,R[t]-C[t], C6-R[t])
print('backlog max viol', maxv)
print('R(T)-C(T)', R[-1]-C[-1], 'sum d', d.sum(), 'sum r', r.sum())
print('q equals P-d+r?', np.max(np.abs(q - (P-d+r))))
# Check LP objective maybe
print('d list head', d[:10])
