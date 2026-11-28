import numpy as np
sol=np.load('/work/solution_flex_orig.npz')
P=float(sol['P']); d=sol['d']; r=sol['r']; T=len(d)
C=np.cumsum(d); R=np.cumsum(r)
print('P',P)
print('sum d, r', d.sum(), r.sum(), 'epsPT', 0.001*P*T)
print('C-R min', (C-R).min())
# For each t, R(t)-C(t-6) with Cprev=0 for t<6
Cprev=np.concatenate([np.zeros(6), C[:-6]])
print('R-Cprev min', (R-Cprev).min())
print('final diff', C[-1]-R[-1])
print('d bounds', d.min(), d.max()-0.3*P)
print('r bounds', r.min(), r.max()-0.15*P)
y=P-d+r
print('y min', y.min(), 'y>=0', y.min()>=0)
# print some stats
print('nonzero d/r', np.sum(d>1e-9), np.sum(r>1e-9))
print('sum y', y.sum(), 'P*T', P*T)
# Check hours where d and r both positive
both=np.sum((d>1e-9)&(r>1e-9))
print('both positive hours', both)
