import numpy as np
b=np.load('bounds2.npz'); Gup=b['Gup']; T=len(Gup)
x=np.load('lp_res2.npy'); P=x[0]; d=x[1:T+1]; z=x[T+1:2*T+1]
print('sum max(0,P-Gup)', np.maximum(0,P-Gup).sum(), 'budget', 0.001*T*P)
print('sum d', d.sum())
print('max deficit', (P-Gup).max(), 'num Gup<P', (Gup<P).sum())
# solve f(P)=0
from scipy.optimize import brentq
def f(P): return np.maximum(0,P-Gup).sum()-0.001*T*P
print(f(205.2), f(216.0), f(220))
Pr=brentq(f,205.3,400)
print('root',Pr)
print('num hours deficit', (Gup<Pr).sum())
