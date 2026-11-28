import numpy as np, pandas as pd
from scipy.optimize import linprog
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
s=np.load('sched.npz'); d=s['d']; r=s['r']; phi=s['phi']
defi=np.maximum(0.0,P-highs)
print("min over t of (d-r-def):", np.min(d-r-defi), "argmin", np.argmin(d-r-defi)+1)
print("sum def", defi.sum(), "sum d-r", (d-r).sum(), "sum d", d.sum(), "sum r", r.sum())
print("phiP", phi*P, "dmax", d.max())
print(pd.DataFrame({'t':np.arange(1,T+1),'def':defi.round(2),'d':d.round(2),'r':r.round(2),'d-r':(d-r).round(2)}).iloc[38:50].to_string())
