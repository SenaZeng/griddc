import numpy as np, pandas as pd
sol=np.load('lp_solution.npz'); P=float(sol['P'][0]); x=sol['x']; h=np.load('bounds.npz')['h']
B=3014.16; total_cap=3405.0
S=h*B+x
print('S min max', S.min(), S.max(), 'total_cap', total_cap)
print('x min max', x.min(), x.max(), 'P', P)
print('any gen > max?', (S>total_cap).any())
# check d/r bounds and x range
d=sol['d']; r=sol['r']
print('d max', d.max(), 'r max', r.max(), 'phiP',0.3*P,'rhoP',0.15*P)
print('x min should >=0.7P', x.min(), 0.7*P)
