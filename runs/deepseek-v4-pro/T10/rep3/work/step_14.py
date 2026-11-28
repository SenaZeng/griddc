import numpy as np
d=np.load('coeffs.npz')
C=d['C']; D=d['D']; normal=d['normal']; L0=float(d['L0']); S=float(d['S']); h=d['h']; T=len(h)
LB=np.full(T, -np.inf)
UB=np.full(T, np.inf)
Dzero_bad=[]
for k in range(len(C)):
    c=C[k]; dd=D[k]; n=normal[k]
    if abs(dd)<1e-12:
        # q independent; must hold for all h
        if np.any(np.abs(c*h)>n+1e-9):
            bad=np.where(np.abs(c*h)>n+1e-9)[0]
            Dzero_bad.append((k,bad))
    elif dd>1e-12:
        lb=(-n - c*h)/dd
        ub=( n - c*h)/dd
        LB=np.maximum(LB, lb)
        UB=np.minimum(UB, ub)
    else:
        lb=( n - c*h)/dd
        ub=(-n - c*h)/dd
        LB=np.maximum(LB, lb)
        UB=np.minimum(UB, ub)
# capacity q <= S - h L0
UB=np.minimum(UB, S - h*L0)
# q >= 0? d bounds enforce but include for safety
LB=np.maximum(LB, 0.0)
print('Dzero bad', Dzero_bad[:5], 'count', len(Dzero_bad))
print('LB min max', LB.min(), LB.max())
print('UB min max', UB.min(), UB.max())
print('hours LB>UB', np.sum(LB>UB+1e-9))
print('max LB>UB', (LB-UB).max())
np.savez('interval_bounds.npz', LB=LB, UB=UB, h=h, T=T, L0=L0, S=S)
print('saved interval bounds')
