import json, numpy as np, pandas as pd
with open('answer.json') as f: ans=json.load(f)
d=np.array(ans['d'],float); r=np.array(ans['r'],float)
P=158.4; T=len(d)
q=P-d+r
print('sum d', d.sum(), 'sum r', r.sum(), 'diff', d.sum()-r.sum())
print('d range', d.min(), d.max(), 'r range', r.min(), r.max())
print('q range', q.min(), q.max())
C=np.cumsum(d); R=np.cumsum(r)
maxviol=0
for t in range(T):
    C6 = C[t-6] if t>=6 else 0.0
    maxviol=max(maxviol, R[t]-C[t], C6-R[t])
print('backlog max viol', maxviol)
# q bounds from csv
res=pd.read_csv('q_bounds.csv')
Qmin=np.maximum(P*0.7, res.lb.values); Qmax=np.minimum(P*1.15, res.ub.values)
print('q lower viol', (q < Qmin-1e-7).any(), 'q upper viol', (q>Qmax+1e-7).any())
# Check d,r bounds
print('d bound viol', ((d< -1e-9)|(d>0.3*P+1e-9)).any(), 'r bound viol', ((r< -1e-9)|(r>0.15*P+1e-9)).any())
