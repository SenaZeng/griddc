import json, numpy as np, pandas as pd
P=158.4; D=6
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r']); T=168
print('bounds', d.min(), d.max(), r.min(), r.max())
print('sums', d.sum(), r.sum())
C=np.cumsum(d); R=np.cumsum(r)
for t in range(T):
    if R[t] > C[t] + 1e-9:
        print('R>C',t+1)
    prev=C[t-D] if t>=D else 0.0
    if prev > R[t] + 1e-9:
        print('Cprev>R',t+1)
print('cumulative ok')
# check q constraints from stored intervals
inter=np.load('q_intervals_t.npy'); lb=inter[0]; ub=inter[1]
q=P-d+r
print('q lb max slack?', np.min(q-lb), 'q ub slack min', np.min(ub-q))
print('hours q outside?', np.where((q<lb-1e-8)|(q>ub+1e-8))[0][:10])
print('objective', d.sum())