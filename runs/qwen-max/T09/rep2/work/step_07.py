import numpy as np
s = np.load('lp_sol.npz')
dd, rr, lo, up, P = s['d'], s['r'], s['lo'], s['up'], float(s['P'])
T=len(dd); C=np.cumsum(dd); R=np.cumsum(rr)
viol=[]
for t in range(T):
    lb = C[t-6] if t>=6 else 0.0
    if R[t] < lb-1e-9: viol.append((t+1,'lower',lb-R[t]))
    if R[t] > C[t]+1e-9: viol.append((t+1,'upper',R[t]-C[t]))
print(viol[:20], len(viol))
print("max viol", max([v[2] for v in viol], default=0))
print("d range", dd.min(), dd.max(), 0.3*P)
print("r range", rr.min(), rr.max(), 0.15*P)
x=P-dd+rr
print("x-lo min", (x-lo).min(), "up-x min", (up-x).min())