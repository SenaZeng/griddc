import numpy as np, pandas as pd, pickle
d=np.load('d_raw.npy'); r=np.load('r_raw.npy'); P=158.4; T=168
for label,(dd,rr) in {'raw':(d,r),'round6':(np.round(d,6),np.round(r,6))}.items():
    C=np.cumsum(dd); R=np.cumsum(rr)
    viol=[]
    for t in range(T):
        lo=C[t-6] if t-6>=0 else 0.0
        if R[t]-lo < -1e-12: viol.append((t,'low',R[t]-lo))
        if R[t]-C[t] > 1e-12: viol.append((t,'high',R[t]-C[t]))
    print(label, "sum d", dd.sum(), "R-C end", R[-1]-C[-1], "nviol", len(viol), viol[:5])
    print("  d-r-s min", (dd-rr-np.load('s2.npy')).min())