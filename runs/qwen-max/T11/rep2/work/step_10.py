import numpy as np
d=np.load('d.npy'); r=np.load('r.npy'); T=168; D=6
C=np.cumsum(d); R=np.cumsum(r)
lag=np.array([C[t-D] if t>=D else 0.0 for t in range(T)])
v=lag-R
idx=np.where(v>-1e-9)[0]
print('tight lag hours (0-indexed):', idx)
print('their R values:', R[idx])
print('min r', r.min())