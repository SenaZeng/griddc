import numpy as np, pandas as pd
ub=np.load('ub.npy'); T=len(ub)
from scipy.optimize import brentq
def D(P): return np.maximum(0,P-ub).sum()
def f(P): return D(P)-0.001*P*T
print("P_rigid",ub.min())
for P in [205.3,210,215,220,230,240,250]:
    print(P, D(P), 0.001*P*T, D(P)/(0.001*P*T))
try:
    r=brentq(f,205.3,262,xtol=1e-10)
    print("root",r, f(r))
except Exception as e: print(e)
