import numpy as np
d=np.load('coeffs.npz')
C=d['C']; D=d['D']; normal=d['normal']; L0=float(d['L0']); S=float(d['S']); h=d['h']
T=len(h)
def interval(P):
    low=np.full(T, 0.7*P)
    high=np.full(T, 1.15*P)
    high=np.minimum(high, S - h*L0)
    for k in range(len(C)):
        c=C[k]; dd=D[k]; n=normal[k]
        if dd>1e-12:
            lb=(-n - c*h)/dd; ub=(n - c*h)/dd
        elif dd<-1e-12:
            lb=(n - c*h)/dd; ub=(-n - c*h)/dd
        else:
            continue
        low=np.maximum(low, lb); high=np.minimum(high, ub)
    return low, high

def req_def(P):
    low, high = interval(P)
    return np.sum(np.maximum(0, P-high))
for P in [205.2131, 206,207,208,209,210,211,212,213,214,215,216,217,218,219,220]:
    rd=req_def(P)
    print(P, rd, 'budget',0.001*P*T)
