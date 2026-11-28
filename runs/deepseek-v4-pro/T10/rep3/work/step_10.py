import numpy as np
d=np.load('coeffs.npz')
C=d['C']; D=d['D']; normal=d['normal']; L0=float(d['L0']); S=float(d['S']); h=d['h']
T=len(h)
Pmax_cap = S - L0  # at h=1 q=P
print('cap Pmax', Pmax_cap)
# For each branch and hour, compute upper bounds on P
# |C*h + D*P| <= norm -> -norm <= C*h + D*P <= norm
# If D>0: P <= (norm - C*h)/D; P >= (-norm - C*h)/D
# If D<0: P >= (norm - C*h)/D? Let's derive carefully: D*P <= norm - C*h => if D<0, P >= (norm - C*h)/D. And D*P >= -norm - C*h => if D<0, P <= (-norm - C*h)/D.
upper = np.full(T, np.inf)
lower = np.full(T, -np.inf)
for k in range(len(C)):
    c=C[k]; dd=D[k]; n=normal[k]
    if dd > 1e-12:
        ub = (n - c*h)/dd
        lb = (-n - c*h)/dd
    elif dd < -1e-12:
        ub = (-n - c*h)/dd  # because P <= (-norm - C*h)/D (D negative)
        lb = (n - c*h)/dd
    else:
        # no P constraint if |C*h|<=n else impossible
        if np.any(np.abs(c*h) > n + 1e-9):
            print('D=0 branch impossible', k)
        continue
    upper = np.minimum(upper, ub)
    lower = np.maximum(lower, lb)
# also capacity upper from alpha<=1 for h=1 (and all t)
# alpha=(h*L0+P)/S <=1 -> P <= S - h*L0; max at h=1
cap_ub = S - h*L0  # vector
upper = np.minimum(upper, cap_ub)
lower = np.maximum(lower, 0.0)  # P>=0
P_rigid = min(upper.min(), cap_ub.max()) if np.all(lower <= upper) else 0
print('upper min', upper.min(), 'at', np.argmin(upper), 'h', h[np.argmin(upper)])
print('lower max', lower.max(), 'at', np.argmax(lower), 'h', h[np.argmax(lower)])
print('rigid P', P_rigid)
# identify binding constraints at P_rigid
bind = np.argmin(upper)
P=P_rigid
# find branch/hour with upper near
for k in range(len(C)):
    dd=D[k]
    if dd>1e-12:
        ub=(normal[k]-C[k]*h)/dd
    elif dd<-1e-12:
        ub=(-normal[k]-C[k]*h)/dd
    else:
        continue
    m = np.min(ub)
    if abs(m-P_rigid)<1e-6:
        print('binding branch', k, 'D',dd,'at h idx',np.argmin(ub),'h',h[np.argmin(ub)],'flow', C[k]*h[np.argmin(ub)]+dd*P)
